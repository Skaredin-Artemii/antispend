"use client";

import { useEffect, useState } from "react";
import { Bar } from "@/components/Bar";
import { Card } from "@/components";
import { apiFetch } from "@/lib/api";

type Step = { step: string; users: number };
type Spending = { name: string; amount: number; transactions: number };
type Summary = {
  users: { total: number; new_7d: number; activated: number; activation_rate_pct: number };
  activity: { dau: number; wau: number; mau: number };
  retention: { d1: number; d7: number; d30: number };
  onboarding_funnel: Step[];
  import_funnel: Step[];
  categories_distribution: Spending[];
  top_merchants: Spending[];
  events_last_7d: Record<string, number>;
  auto_categorized: { rate_pct: number | null };
};

function SpendingTable({ title, rows }: { title: string; rows: Spending[] }) {
  return (
    <Card className="p-4 overflow-x-auto">
      <h2 className="font-semibold mb-3">{title}</h2>
      <table className="w-full text-sm text-left">
        <thead className="text-muted"><tr><th>Название</th><th>Трат</th><th>Сумма</th></tr></thead>
        <tbody>
          {rows.map((row, i) => <tr key={i} className="border-t border-line">
            <td className="py-2">{row.name}</td><td>{row.transactions}</td>
            <td>{row.amount.toLocaleString("ru-RU")} ₽</td>
          </tr>)}
        </tbody>
      </table>
    </Card>
  );
}

export default function AdminDashboard() {
  const [data, setData] = useState<Summary>();
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<Summary>("/admin/analytics/summary")
      .then(setData)
      .catch(() => setError("Не удалось загрузить аналитику"));
  }, []);

  if (error) return <main className="p-6 text-danger" role="alert">{error}</main>;
  if (!data) return <main className="p-6 text-muted">Загрузка…</main>;

  const metrics = [
    ["Пользователи", data.users.total],
    ["Новые за 7 дней", data.users.new_7d],
    ["Активация", `${data.users.activation_rate_pct}%`],
    ["DAU / WAU / MAU", `${data.activity.dau} / ${data.activity.wau} / ${data.activity.mau}`],
    ["Удержание D1 / D7 / D30", `${data.retention.d1}% / ${data.retention.d7}% / ${data.retention.d30}%`],
    ["Автокатегоризация за 7 дней", data.auto_categorized.rate_pct === null ? "—" : `${data.auto_categorized.rate_pct}%`],
  ] as const;

  return (
    <main className="max-w-4xl mx-auto p-4 pb-12 space-y-4">
      <h1 className="text-2xl font-semibold">Аналитика AntiSpend</h1>
      <div className="grid gap-3 sm:grid-cols-3">
        {metrics.map(([label, value]) => <Card key={label} className="p-4">
          <p className="text-sm text-muted">{label}</p><p className="text-xl">{value}</p>
        </Card>)}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        {([["Онбординг за 7 дней", data.onboarding_funnel], ["Импорт за 7 дней", data.import_funnel]] as const)
          .map(([title, steps]) => <Card className="p-4" key={title}>
            <h2 className="font-semibold mb-3">{title}</h2>
            <ul className="space-y-3">
              {steps.map((step) => <Bar key={step.step} label={step.step} count={step.users}
                maximum={Math.max(0, ...steps.map((item) => item.users))} />)}
            </ul>
          </Card>)}
      </div>
      <SpendingTable title="Категории за месяц" rows={data.categories_distribution} />
      <SpendingTable title="Мерчанты за месяц" rows={data.top_merchants} />
      <Card className="p-4">
        <h2 className="font-semibold mb-3">События за 7 дней</h2>
        <table className="w-full text-sm text-left">
          <thead className="text-muted"><tr><th>Событие</th><th>Количество</th></tr></thead>
          <tbody>{Object.entries(data.events_last_7d).map(([name, count]) => (
            <tr className="border-t border-line" key={name}><td className="py-2">{name}</td><td>{count}</td></tr>
          ))}</tbody>
        </table>
      </Card>
    </main>
  );
}
