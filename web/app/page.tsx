"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import { track } from "@/lib/analytics";
import { CategoryBudget, CategoryBudgetRow } from "@/components/CategoryBudgets";
import {
  BottomNav,
  BottomSheet,
  Button,
  Card,
  CategoryChip,
  EmptyState,
  Input,
  InsightCard,
  ProgressBar,
  StreakBadge,
  ThemeToggle,
} from "@/components";

type Me = {
  id: string;
  email: string;
  display_name: string | null;
  features: string[];
  onboarding_completed_at: string | null;
};
type Category = {
  id: string;
  slug: string;
  name: string;
  icon: string;
  color: string;
  is_default: boolean;
};
type Tx = {
  id: string;
  amount: number;
  currency: string;
  category_id: string | null;
  spent_on: string;
  merchant: string | null;
  note: string | null;
  source: string;
  created_at: string;
};
type TxList = { items: Tx[]; total: number; limit: number; offset: number };
type Budget = {
  id: string;
  period: string;
  amount: number;
  currency: string;
  updated_at: string;
};
type Insight = {
  id: string;
  type: string;
  title: string;
  description: string;
  severity: "info" | "success" | "warning" | "danger";
  meta: Record<string, unknown>;
};
type Streak = { days: number; last_date: string | null };
type ReminderDue = { due: boolean; reason: string | null };

export default function Home() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [categoryBudgets, setCategoryBudgets] = useState<CategoryBudget[]>([]);
  const [budget, setBudget] = useState<Budget | null>(null);
  const [txs, setTxs] = useState<Tx[]>([]);
  const [txsTotal, setTxsTotal] = useState(0);
  const [cats, setCats] = useState<Category[]>([]);
  const [insights, setInsights] = useState<Insight[]>([]);
  const [streak, setStreak] = useState<Streak | null>(null);
  const [reminderDue, setReminderDue] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [amount, setAmount] = useState("");
  const [merchant, setMerchant] = useState("");
  const [categoryId, setCategoryId] = useState<string>("");

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    void track("app_opened");
    apiFetch<CategoryBudget[]>("/me/category-budgets").then(setCategoryBudgets).catch(() => {});
    (async () => {
      try {
        const meData = await apiFetch<Me>("/me");
        if (!meData.onboarding_completed_at) {
          router.replace("/onboarding");
          return;
        }
        setMe(meData);

        const [txResp, catData, budgetData, insightData, streakData] = await Promise.all([
          apiFetch<TxList>("/transactions?limit=5"),
          apiFetch<Category[]>("/categories"),
          apiFetch<Budget | null>("/me/budget"),
          apiFetch<Insight[]>("/me/insights"),
          apiFetch<Streak>("/me/insights/streak"),
        ]);
        setTxs(txResp.items);
        setTxsTotal(txResp.total);
        setCats(catData);
        setBudget(budgetData);
        setInsights(insightData);
        setStreak(streakData);

        // напоминания — отдельно, чтобы не ломать главную
        try {
          const due = await apiFetch<ReminderDue>("/me/reminders/due");
          setReminderDue(due.due);
        } catch {}
      } catch (err) {
        if (err instanceof Error && err.message !== "unauthorized") setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, [router]);

  const monthTotal = useMemo(() => {
    const month = new Date().toISOString().slice(0, 7);
    return txs
      .filter((t) => t.spent_on.startsWith(month))
      .reduce((s, t) => s + Number(t.amount), 0);
  }, [txs]);

  const budgetAmount = budget?.amount ?? 0;
  const remaining = budgetAmount - monthTotal;
  const ratio = budgetAmount > 0 ? monthTotal / budgetAmount : 0;
  const tone = ratio > 0.9 ? "danger" : ratio > 0.7 ? "accent" : "primary";

  const todayLabel = new Date().toLocaleDateString("ru-RU", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });

  async function addTx(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const today = new Date().toISOString().slice(0, 10);
      const newTx = await apiFetch<Tx>("/transactions", {
        method: "POST",
        body: JSON.stringify({
          amount: Number(amount),
          spent_on: today,
          merchant: merchant || null,
          category_id: categoryId || null,
        }),
      });
      setTxs([newTx, ...txs.slice(0, 4)]);
      setTxsTotal(txsTotal + 1);
      setAmount("");
      setMerchant("");
      setCategoryId("");
      setSheetOpen(false);
      apiFetch<CategoryBudget[]>("/me/category-budgets").then(setCategoryBudgets).catch(() => {});

      // перезапросим инсайты, streak и due
      try {
        const [freshInsights, freshStreak, freshDue] = await Promise.all([
          apiFetch<Insight[]>("/me/insights"),
          apiFetch<Streak>("/me/insights/streak"),
          apiFetch<ReminderDue>("/me/reminders/due"),
        ]);
        setInsights(freshInsights);
        setStreak(freshStreak);
        setReminderDue(freshDue.due);
      } catch {}
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setSubmitting(false);
    }
  }

  function logout() {
    clearToken();
    router.push("/login");
  }

  if (loading) return <main className="p-6 text-muted">Загрузка...</main>;

  return (
    <main className="min-h-dvh max-w-2xl mx-auto p-4 pb-32">
      <header className="flex items-center justify-between mb-6">
        <div>
          <p className="text-muted text-sm capitalize">{todayLabel}</p>
          <h1 className="text-2xl font-semibold">Сегодня</h1>
        </div>
        <div className="flex gap-2">
          <ThemeToggle />
          <Button variant="ghost" onClick={logout}>
            Выйти
          </Button>
        </div>
      </header>

      {streak && streak.days >= 2 && (
        <div className="mb-3">
          <StreakBadge days={streak.days} />
        </div>
      )}

      {reminderDue && (
        <Card className="p-4 mb-4 border-accent/60">
          <p className="font-medium">Ты ещё не записал траты сегодня</p>
          <p className="text-sm text-muted mt-1">Пара секунд — и картина дня полная.</p>
          <Button className="mt-3" onClick={() => setSheetOpen(true)}>
            Добавить трату
          </Button>
        </Card>
      )}

      {categoryBudgets.length > 0 && (
        <Card className="p-4 mb-4 space-y-3">
          <h2 className="font-semibold">Бюджеты по категориям</h2>
          {categoryBudgets.slice(0, 3).map((item) => <CategoryBudgetRow key={item.category_id} budget={item} />)}
        </Card>
      )}

      <Card className="p-5 mb-4">
        {budgetAmount > 0 ? (
          <>
            <p className="text-muted text-sm">
              {remaining >= 0 ? "Осталось на месяц" : "Перерасход"}
            </p>
            <p
              className={`text-3xl font-semibold tabular-nums mt-1 ${
                remaining < 0 ? "text-danger" : ""
              }`}
            >
              {Math.abs(remaining).toLocaleString("ru-RU")} ₽
            </p>
            <p className="text-muted text-sm mt-1">
              из {budgetAmount.toLocaleString("ru-RU")} · потрачено{" "}
              {monthTotal.toLocaleString("ru-RU")} ₽
            </p>
            <div className="mt-3">
              <ProgressBar value={ratio} tone={tone} />
            </div>
          </>
        ) : (
          <>
            <p className="text-muted text-sm">Потрачено в этом месяце</p>
            <p className="text-3xl font-semibold tabular-nums mt-1">
              {monthTotal.toLocaleString("ru-RU")} ₽
            </p>
            <p className="text-muted text-sm mt-1">Бюджет не задан</p>
          </>
        )}
      </Card>

      {insights.length > 0 && (
        <section className="mb-4">
          <div className="flex items-center justify-between mb-2">
            <h2 className="font-medium">Инсайты</h2>
            {insights.length > 3 && (
              <Link href="/insights" className="text-sm text-primary underline">
                Все ({insights.length})
              </Link>
            )}
          </div>
          <div className="space-y-2">
            {insights.slice(0, 3).map((i) => (
              <InsightCard key={i.id} insight={i} />
            ))}
          </div>
        </section>
      )}

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      <div className="flex items-center justify-between mb-3">
        <h2 className="font-medium">
          Последние траты{" "}
          {txsTotal > txs.length && (
            <span className="text-muted text-sm">(всего {txsTotal})</span>
          )}
        </h2>
      </div>

      {txs.length === 0 ? (
        <Card>
          <EmptyState
            title="Пока нет трат"
            description="Добавьте первую — это займёт пару секунд."
            action={<Button onClick={() => setSheetOpen(true)}>Добавить трату</Button>}
          />
        </Card>
      ) : (
        <>
          <ul className="space-y-2">
            {txs.map((t) => {
              const cat = cats.find((c) => c.id === t.category_id);
              return (
                <li key={t.id}>
                  <Card className="p-4 flex justify-between items-center">
                    <div className="flex items-center gap-3">
                      <span
                        className="w-8 h-8 rounded-full"
                        style={{ backgroundColor: cat?.color ?? "#6B6862", opacity: 0.25 }}
                      />
                      <div>
                        <p className="font-medium">
                          {t.merchant || cat?.name || "Без названия"}
                        </p>
                        <p className="text-xs text-muted">
                          {cat?.name ? `${cat.name} · ` : ""}
                          {t.spent_on}
                        </p>
                      </div>
                    </div>
                    <p className="font-semibold tabular-nums">
                      −{Number(t.amount).toLocaleString("ru-RU")} {t.currency}
                    </p>
                  </Card>
                </li>
              );
            })}
          </ul>

          <div className="mt-3 text-center">
            <Link href="/reports" className="text-sm text-primary underline">
              Смотреть все траты
            </Link>
          </div>
        </>
      )}

      <button
        type="button"
        onClick={() => setSheetOpen(true)}
        aria-label="Добавить трату"
        className="fixed bottom-24 right-6 w-14 h-14 rounded-full bg-primary text-primary-ink text-2xl shadow-card hover:opacity-90 transition"
      >
        +
      </button>

      <BottomSheet open={sheetOpen} onClose={() => setSheetOpen(false)} title="Новая трата">
        <form onSubmit={addTx} className="space-y-3">
          <Input
            type="number"
            required
            min="0.01"
            step="0.01"
            placeholder="Сумма"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            autoFocus
          />
          <Input
            type="text"
            placeholder="Мерчант (необязательно)"
            value={merchant}
            onChange={(e) => setMerchant(e.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            {cats.map((c) => (
              <CategoryChip
                key={c.id}
                name={c.name}
                color={c.color}
                selected={categoryId === c.id}
                onClick={() => setCategoryId(categoryId === c.id ? "" : c.id)}
              />
            ))}
          </div>
          <Button type="submit" size="lg" fullWidth disabled={submitting}>
            {submitting ? "Сохраняем..." : "Сохранить"}
          </Button>
        </form>
      </BottomSheet>

      <BottomNav />
    </main>
  );
}