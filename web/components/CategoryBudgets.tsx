"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { BottomSheet, Button, Input, ProgressBar } from "./index";
import { SettingsSection } from "./SettingsSection";

export type CategoryBudget = {
  category_id: string;
  category_name: string;
  amount: number;
  spent: number;
};

type Category = { id: string; name: string };

export function CategoryBudgetRow({ budget }: { budget: CategoryBudget }) {
  const ratio = budget.spent / budget.amount;
  const over = ratio > 1;
  return (
    <div className="space-y-2">
      <div className="flex items-start justify-between gap-2 text-sm">
        <p>{budget.category_name}</p>
        <p className={over ? "text-danger" : "text-muted"}>
          {budget.spent.toLocaleString("ru-RU")} / {budget.amount.toLocaleString("ru-RU")} ₽
        </p>
      </div>
      <ProgressBar value={ratio} tone={over ? "danger" : "primary"} />
      {over && <p className="text-xs text-danger">Лимит превышен</p>}
    </div>
  );
}

export function CategoryBudgets() {
  const [budgets, setBudgets] = useState<CategoryBudget[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState("");
  const [amount, setAmount] = useState("");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      apiFetch<CategoryBudget[]>("/me/category-budgets"),
      apiFetch<Category[]>("/categories"),
    ]).then(([limits, available]) => {
      setBudgets(limits);
      setCategories(available);
    }).catch(() => setError("Не удалось загрузить бюджеты"));
  }, []);

  function edit(budget?: CategoryBudget) {
    setError("");
    setEditing(Boolean(budget));
    setCategory(budget?.category_id ?? "");
    setAmount(budget ? String(budget.amount) : "");
    setOpen(true);
  }

  async function save(remove: boolean) {
    setBusy(true);
    setError("");
    try {
      const path = `/me/category-budgets/${category}`;
      if (remove) {
        await apiFetch<void>(path, { method: "DELETE" });
        setBudgets((previous) => previous.filter((budget) => budget.category_id !== category));
      } else {
        const updated = await apiFetch<CategoryBudget>(path, {
          method: "PUT", body: JSON.stringify({ amount }),
        });
        setBudgets((previous) => [
          ...previous.filter((budget) => budget.category_id !== category), updated,
        ]);
      }
      setOpen(false);
    } catch {
      setError("Не удалось изменить лимит");
    } finally {
      setBusy(false);
    }
  }

  return (
    <SettingsSection title="Бюджеты по категориям">
      <div className="p-4 space-y-4">
        {budgets.map((budget) => (
          <div className="space-y-2" key={budget.category_id}>
            <CategoryBudgetRow budget={budget} />
            <Button variant="ghost" onClick={() => edit(budget)}>Изменить лимит</Button>
          </div>
        ))}
        <Button onClick={() => edit()} disabled={!categories.some((item) => !budgets.some((budget) => budget.category_id === item.id))}>
          Добавить лимит
        </Button>
        {!open && error && <p role="alert" className="text-danger text-sm">{error}</p>}
      </div>
      <BottomSheet title={editing ? "Изменить лимит" : "Новый лимит"} open={open} onClose={() => {
        if (!busy) setOpen(false);
      }}>
        <form className="space-y-3" onSubmit={(event) => {
          event.preventDefault();
          void save(false);
        }}>
          <label className="block text-sm">
            Категория
            <select className="mt-1 w-full rounded-xl border border-line bg-bg p-2" required
              value={category} disabled={editing || busy} onChange={(event) => setCategory(event.target.value)}>
              <option value="">Выбрать категорию</option>
              {categories.filter((item) => item.id === category || !budgets.some((budget) => budget.category_id === item.id))
                .map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
          <label className="block text-sm">
            Лимит на месяц, ₽
            <Input required type="number" min="0.01" step="0.01" value={amount}
              onChange={(event) => setAmount(event.target.value)} />
          </label>
          {error && <p role="alert" className="text-danger text-sm">{error}</p>}
          <Button type="submit" fullWidth disabled={busy || !category}>Сохранить</Button>
          {editing && <Button type="button" variant="danger" fullWidth disabled={busy} onClick={() => void save(true)}>Удалить лимит</Button>}
        </form>
      </BottomSheet>
    </SettingsSection>
  );
}
