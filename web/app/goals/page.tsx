"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import {
  BottomNav,
  BottomSheet,
  Button,
  Card,
  EmptyState,
  Input,
  ProgressRing,
  ThemeToggle,
} from "@/components";

type Goal = {
  id: string;
  title: string;
  target_amount: number;
  current_amount: number;
  currency: string;
  deadline: string | null;
  created_at: string;
};

export default function GoalsPage() {
  const router = useRouter();
  const [goals, setGoals] = useState<Goal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [target, setTarget] = useState("");
  const [deadline, setDeadline] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [contributeGoal, setContributeGoal] = useState<Goal | null>(null);
  const [contributeAmount, setContributeAmount] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    (async () => {
      try {
        const data = await apiFetch<Goal[]>("/me/goals");
        setGoals(data);
      } catch (err) {
        if (err instanceof Error && err.message !== "unauthorized") setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, [router]);

  async function createGoal(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await apiFetch<Goal>("/me/goals", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim(),
          target_amount: Number(target),
          currency: "RUB",
          deadline: deadline || null,
        }),
      });
      setGoals([created, ...goals]);
      setTitle("");
      setTarget("");
      setDeadline("");
      setCreateOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setSubmitting(false);
    }
  }

  async function contribute(e: React.FormEvent) {
    e.preventDefault();
    if (!contributeGoal) return;
    setSubmitting(true);
    setError(null);
    try {
      const updated = await apiFetch<Goal>(`/me/goals/${contributeGoal.id}/contribute`, {
        method: "POST",
        body: JSON.stringify({ amount: Number(contributeAmount) }),
      });
      setGoals(goals.map((g) => (g.id === updated.id ? updated : g)));
      setContributeGoal(null);
      setContributeAmount("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setSubmitting(false);
    }
  }

  async function deleteGoal(id: string) {
    if (!confirm("Удалить цель?")) return;
    try {
      await apiFetch(`/me/goals/${id}`, { method: "DELETE" });
      setGoals(goals.filter((g) => g.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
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
          <p className="text-muted text-sm">Мои</p>
          <h1 className="text-2xl font-semibold">Цели</h1>
        </div>
        <div className="flex gap-2">
          <ThemeToggle />
          <Button variant="ghost" onClick={logout}>
            Выйти
          </Button>
        </div>
      </header>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      {goals.length === 0 ? (
        <Card>
          <EmptyState
            title="Целей пока нет"
            description="Поставь цель — и мы будем показывать прогресс."
            action={<Button onClick={() => setCreateOpen(true)}>Создать цель</Button>}
          />
        </Card>
      ) : (
        <ul className="space-y-3">
          {goals.map((g) => {
            const ratio = g.target_amount > 0 ? g.current_amount / g.target_amount : 0;
            const done = ratio >= 1;
            const tone = done ? "success" : ratio > 0.7 ? "accent" : "primary";
            return (
              <li key={g.id}>
                <Card className="p-4">
                  <div className="flex items-center gap-4">
                    <ProgressRing value={ratio} tone={tone} size={72} stroke={8} />
                    <div className="flex-1 min-w-0">
                      <p className="font-medium truncate">{g.title}</p>
                      <p className="text-sm text-muted tabular-nums mt-0.5">
                        {Number(g.current_amount).toLocaleString("ru-RU")} /{" "}
                        {Number(g.target_amount).toLocaleString("ru-RU")} {g.currency}
                      </p>
                      {g.deadline && (
                        <p className="text-xs text-muted mt-0.5">до {g.deadline}</p>
                      )}
                      {done && <p className="text-xs text-success mt-0.5">Цель достигнута</p>}
                    </div>
                  </div>
                  <div className="flex gap-2 mt-3">
                    <Button
                      variant="accent"
                      size="md"
                      fullWidth
                      onClick={() => setContributeGoal(g)}
                      disabled={done}
                    >
                      {done ? "Готово" : "Пополнить"}
                    </Button>
                    <Button variant="ghost" size="md" onClick={() => deleteGoal(g.id)}>
                      Удалить
                    </Button>
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}

      <button
        type="button"
        onClick={() => setCreateOpen(true)}
        aria-label="Создать цель"
        className="fixed bottom-24 right-6 w-14 h-14 rounded-full bg-primary text-primary-ink text-2xl shadow-card hover:opacity-90 transition"
      >
        +
      </button>

      <BottomSheet open={createOpen} onClose={() => setCreateOpen(false)} title="Новая цель">
        <form onSubmit={createGoal} className="space-y-3">
          <Input
            type="text"
            required
            placeholder="Например, наушники"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            autoFocus
          />
          <Input
            type="number"
            required
            min="1"
            step="1"
            placeholder="Сумма цели, ₽"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
          />
          <Input
            type="date"
            placeholder="Дедлайн (необязательно)"
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
          />
          <Button type="submit" size="lg" fullWidth disabled={submitting}>
            {submitting ? "Создаём..." : "Создать"}
          </Button>
        </form>
      </BottomSheet>

      <BottomSheet
        open={contributeGoal !== null}
        onClose={() => setContributeGoal(null)}
        title={contributeGoal ? `Пополнить: ${contributeGoal.title}` : ""}
      >
        <form onSubmit={contribute} className="space-y-3">
          <Input
            type="number"
            required
            min="1"
            step="1"
            placeholder="Сумма, ₽"
            value={contributeAmount}
            onChange={(e) => setContributeAmount(e.target.value)}
            autoFocus
          />
          <Button type="submit" size="lg" fullWidth disabled={submitting}>
            {submitting ? "Сохраняем..." : "Пополнить"}
          </Button>
        </form>
      </BottomSheet>

      <BottomNav />
    </main>
  );
}