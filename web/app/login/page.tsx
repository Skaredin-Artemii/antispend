"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Input, ThemeToggle } from "@/components";
import { setToken } from "@/lib/api";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [devToken, setDevToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);
  const [linkToken, setLinkToken] = useState<string | null>(null);

  useEffect(() => {
    const url = new URL(window.location.href);
    const token = url.searchParams.get("token");
    if (token) {
      setLinkToken(token);
      url.searchParams.delete("token");
      window.history.replaceState(window.history.state, "", url);
    }
  }, []);

  async function requestLink(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/v1/auth/magic-link/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setDevToken(data.dev_token ?? null);
      setSent(!data.dev_token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  }

  async function consume(token: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/auth/magic-link/consume`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setToken(data.access_token);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-dvh flex items-center justify-center p-4 relative">
      <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div>
      <Card className="w-full max-w-sm p-6">
        <h1 className="text-2xl font-semibold mb-1">Вход в AntiSpend</h1>
        <p className="text-muted text-sm mb-6">Введите email — пришлём ссылку для входа.</p>

        <form onSubmit={requestLink} className="space-y-3">
          <Input
            type="email"
            required
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Button type="submit" size="lg" fullWidth disabled={loading}>
            {loading ? "Отправляем..." : "Получить ссылку"}
          </Button>
        </form>

        {error && <p className="text-danger text-sm mt-3">{error}</p>}

        {sent && <p className="text-success text-sm mt-3" role="status">Проверьте почту.</p>}
        {linkToken && <Button className="mt-4" fullWidth disabled={loading} onClick={() => consume(linkToken)}>
          Войти по ссылке
        </Button>}
        {devToken && (
          <div className="mt-5 p-3 rounded-xl bg-bg border border-line">
            <p className="text-xs text-muted mb-2">dev-режим: токен получен</p>
            <Button variant="accent" fullWidth onClick={() => consume(devToken)} disabled={loading}>
              Войти по dev-токену
            </Button>
          </div>
        )}
      </Card>
    </main>
  );
}