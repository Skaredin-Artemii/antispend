"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";

type Me = { id: string; email: string; display_name: string | null; features: string[] };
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

export default function Home() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [txs, setTxs] = useState<Tx[]>([]);
  const [cats, setCats] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [amount, setAmount] = useState("");
  const [merchant, setMerchant] = useState("");
  const [categoryId, setCategoryId] = useState<string>("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    (async () => {
      try {
        const [meData, txData, catData] = await Promise.all([
          apiFetch<Me>("/me"),
          apiFetch<Tx[]>("/transactions"),
          apiFetch<Category[]>("/categories"),
        ]);
        setMe(meData);
        setTxs(txData);
        setCats(catData);
      } catch (err) {
        if (err instanceof Error && err.message !== "unauthorized") {
          setError(err.message);
        }
      } finally {
        setLoading(false);
      }
    })();
  }, [router]);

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
      setTxs([newTx, ...txs]);
      setAmount("");
      setMerchant("");
      setCategoryId("");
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
    <main className="min-h-dvh max-w-2xl mx-auto p-4">
      <header className="flex items-center justify-between mb-6">
        <div>
          <p className="text-muted text-sm">{me?.email}</p>
          <h1 className="text-2xl font-semibold">Мои траты</h1>
        </div>
        <button onClick={logout} className="text-sm text-muted underline">
          Выйти
        </button>
      </header>

      {me && (
        <section className="bg-surface rounded-2xl shadow-card p-4 mb-4">
          <p className="text-sm text-muted">Активных фич: {me.features.length}</p>
          <p className="text-xs text-muted mt-1">
            {me.features.includes("goals.unlimited")
              ? "✓ Premium активен (бесплатно)"
              : "Базовый тариф"}
          </p>
        </section>
      )}

      <section className="bg-surface rounded-2xl shadow-card p-4 mb-4">
        <h2 className="font-medium mb-3">Добавить трату</h2>
        <form onSubmit={addTx} className="space-y-2">
          <input
            type="number"
            required
            min="0.01"
            step="0.01"
            placeholder="Сумма"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            className="w-full px-4 py-3 rounded-xl border border-line bg-bg outline-none focus:border-primary"
          />
          <input
            type="text"
            placeholder="Мерчант (необязательно)"
            value={merchant}
            onChange={(e) => setMerchant(e.target.value)}
            className="w-full px-4 py-3 rounded-xl border border-line bg-bg outline-none focus:border-primary"
          />
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="w-full px-4 py-3 rounded-xl border border-line bg-bg outline-none focus:border-primary"
          >
            <option value="">Без категории</option>
            {cats.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={submitting}
            className="w-full px-4 py-3 rounded-xl bg-primary text-white font-medium disabled:opacity-50"
          >
            {submitting ? "Сохраняем..." : "Сохранить"}
          </button>
        </form>
      </section>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      <section>
        <h2 className="font-medium mb-3">История ({txs.length})</h2>
        {txs.length === 0 ? (
          <p className="text-muted text-sm">Пока нет трат.</p>
        ) : (
          <ul className="space-y-2">
            {txs.map((t) => (
              <li
                key={t.id}
                className="bg-surface rounded-xl shadow-card p-4 flex justify-between"
              >
                <div>
                  <p className="font-medium">{t.merchant || "Без названия"}</p>
                  <p className="text-xs text-muted">{t.spent_on}</p>
                </div>
                <p className="font-semibold tabular-nums">
                  {t.amount.toLocaleString("ru-RU")} {t.currency}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}