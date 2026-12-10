"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, getToken } from "@/lib/api";
import { track } from "@/lib/analytics";
import { BottomNav, Card, EmptyState, InsightCard, ThemeToggle } from "@/components";

type Insight = {
  id: string;
  type: string;
  title: string;
  description: string;
  severity: "info" | "success" | "warning" | "danger";
  meta: Record<string, unknown>;
};

const SEVERITY_LABEL: Record<Insight["severity"], string> = {
  danger: "Критично",
  warning: "Внимание",
  info: "Наблюдение",
  success: "Хорошо",
};

const SEVERITY_ORDER: Insight["severity"][] = ["danger", "warning", "info", "success"];

export default function InsightsPage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    void track("insights_page_opened");
    setReady(true);
    (async () => {
      try {
        const data = await apiFetch<Insight[]>("/me/insights");
        setInsights(data);
      } catch (err) {
        if (err instanceof Error && err.message !== "unauthorized") setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, [router]);

  if (!ready || loading) return <main className="p-6 text-muted">Загрузка...</main>;

  const grouped = SEVERITY_ORDER.map((sev) => ({
    severity: sev,
    items: insights.filter((i) => i.severity === sev),
  })).filter((g) => g.items.length > 0);

  return (
    <main className="min-h-dvh max-w-2xl mx-auto p-4 pb-32">
      <header className="flex items-center justify-between mb-6">
        <div>
          <p className="text-muted text-sm">
            <Link href="/" className="underline">
              ← На главную
            </Link>
          </p>
          <h1 className="text-2xl font-semibold">Инсайты</h1>
        </div>
        <ThemeToggle />
      </header>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      {insights.length === 0 ? (
        <Card>
          <EmptyState
            title="Инсайтов пока нет"
            description="Добавь пару трат — и мы начнём находить закономерности."
          />
        </Card>
      ) : (
        <div className="space-y-6">
          {grouped.map((group) => (
            <section key={group.severity}>
              <h2 className="text-sm text-muted font-medium mb-2">
                {SEVERITY_LABEL[group.severity]}
              </h2>
              <div className="space-y-2">
                {group.items.map((i) => (
                  <InsightCard key={i.id} insight={i} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      <BottomNav />
    </main>
  );
}