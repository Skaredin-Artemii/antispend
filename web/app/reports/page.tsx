"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import {
  BottomNav,
  Button,
  Card,
  CategoryChip,
  EmptyState,
  Input,
  ThemeToggle,
} from "@/components";

type Category = {
  id: string;
  slug: string;
  name: string;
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

const PAGE = 50;

export default function ReportsPage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [cats, setCats] = useState<Category[]>([]);
  const [items, setItems] = useState<Tx[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [q, setQ] = useState("");

  const queryString = useMemo(() => {
    const p = new URLSearchParams();
    p.set("limit", String(PAGE));
    p.set("offset", String(offset));
    if (fromDate) p.set("from_date", fromDate);
    if (toDate) p.set("to_date", toDate);
    if (categoryId) p.set("category_id", categoryId);
    if (q.trim()) p.set("q", q.trim());
    return p.toString();
  }, [fromDate, toDate, categoryId, q, offset]);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    setReady(true);
    apiFetch<Category[]>("/categories").then(setCats).catch(() => {});
  }, [router]);

  useEffect(() => {
    if (!ready) return;
    const isFirst = offset === 0;
    if (isFirst) setLoading(true);
    else setLoadingMore(true);

    (async () => {
      try {
        const data = await apiFetch<TxList>(`/transactions?${queryString}`);
        setItems((prev) => (isFirst ? data.items : [...prev, ...data.items]));
        setTotal(data.total);
      } catch (err) {
        if (err instanceof Error && err.message !== "unauthorized") setError(err.message);
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
    })();
  }, [ready, queryString, offset]);

  const grouped = useMemo(() => {
    const map = new Map<string, Tx[]>();
    for (const t of items) {
      const arr = map.get(t.spent_on) ?? [];
      arr.push(t);
      map.set(t.spent_on, arr);
    }
    return Array.from(map.entries());
  }, [items]);

  const sum = useMemo(
    () => items.reduce((s, t) => s + Number(t.amount), 0),
    [items]
  );

  function resetAndReload() {
    setOffset(0);
    setItems([]);
  }

  function logout() {
    clearToken();
    router.push("/login");
  }

  if (!ready || (loading && offset === 0 && items.length === 0)) {
    return <main className="p-6 text-muted">Загрузка...</main>;
  }

  const hasMore = items.length < total;

  return (
    <main className="min-h-dvh max-w-2xl mx-auto p-4 pb-32">
      <header className="flex items-center justify-between mb-6">
        <div>
          <p className="text-muted text-sm">
            <Link href="/" className="underline">
              ← На главную
            </Link>
          </p>
          <h1 className="text-2xl font-semibold">Все траты</h1>
        </div>
        <div className="flex gap-2">
          <ThemeToggle />
          <Button variant="ghost" onClick={logout}>
            Выйти
          </Button>
        </div>
      </header>

      <Card className="p-4 mb-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="text-xs text-muted block mb-1">С даты</label>
            <Input
              type="date"
              value={fromDate}
              onChange={(e) => {
                setFromDate(e.target.value);
                resetAndReload();
              }}
            />
          </div>
          <div>
            <label className="text-xs text-muted block mb-1">По дату</label>
            <Input
              type="date"
              value={toDate}
              onChange={(e) => {
                setToDate(e.target.value);
                resetAndReload();
              }}
            />
          </div>
        </div>
        <div className="mt-3">
          <label className="text-xs text-muted block mb-1">Поиск</label>
          <Input
            type="text"
            placeholder="Мерчант или заметка"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              resetAndReload();
            }}
          />
        </div>
        <div className="mt-3">
          <p className="text-xs text-muted mb-2">Категория</p>
          <div className="flex flex-wrap gap-2">
            <CategoryChip
              name="Все"
              color="#6B6862"
              selected={categoryId === ""}
              onClick={() => {
                setCategoryId("");
                resetAndReload();
              }}
            />
            {cats.map((c) => (
              <CategoryChip
                key={c.id}
                name={c.name}
                color={c.color}
                selected={categoryId === c.id}
                onClick={() => {
                  setCategoryId(c.id);
                  resetAndReload();
                }}
              />
            ))}
          </div>
        </div>
      </Card>

      <div className="flex justify-between items-center mb-3">
        <p className="text-sm text-muted">
          Найдено: <span className="text-ink font-medium tabular-nums">{total}</span>
        </p>
        <p className="text-sm text-muted">
          Сумма: <span className="text-ink font-medium tabular-nums">
            {sum.toLocaleString("ru-RU")} ₽
          </span>
        </p>
      </div>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      {items.length === 0 ? (
        <Card>
          <EmptyState
            title="Ничего не найдено"
            description="Попробуйте изменить фильтры или добавить трату."
            action={
              <Link href="/">
                <Button>На главную</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="space-y-4">
          {grouped.map(([day, txs]) => {
            const daySum = txs.reduce((s, t) => s + Number(t.amount), 0);
            return (
              <section key={day}>
                <div className="flex justify-between items-center mb-2 sticky top-0 bg-bg/90 backdrop-blur py-1">
                  <p className="text-sm font-medium">{day}</p>
                  <p className="text-sm text-muted tabular-nums">
                    −{daySum.toLocaleString("ru-RU")} ₽
                  </p>
                </div>
                <ul className="space-y-2">
                  {txs.map((t) => {
                    const cat = cats.find((c) => c.id === t.category_id);
                    return (
                      <li key={t.id}>
                        <Card className="p-4 flex justify-between items-center">
                          <div className="flex items-center gap-3">
                            <span
                              className="w-8 h-8 rounded-full"
                              style={{
                                backgroundColor: cat?.color ?? "#6B6862",
                                opacity: 0.25,
                              }}
                            />
                            <div>
                              <p className="font-medium">
                                {t.merchant || cat?.name || "Без названия"}
                              </p>
                              <p className="text-xs text-muted">
                                {cat?.name ?? "Без категории"}
                                {t.note ? ` · ${t.note}` : ""}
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
              </section>
            );
          })}
        </div>
      )}

      {hasMore && (
        <div className="mt-4 text-center">
          <Button
            variant="ghost"
            onClick={() => setOffset(offset + PAGE)}
            disabled={loadingMore}
          >
            {loadingMore ? "Загружаем..." : "Загрузить ещё"}
          </Button>
        </div>
      )}

      <BottomNav />
    </main>
  );
}