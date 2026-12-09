"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { setToken } from "@/lib/api";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [devToken, setDevToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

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
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  }

  async function consume() {
    if (!devToken) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/auth/magic-link/consume`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: devToken }),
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
    <main className="min-h-dvh flex items-center justify-center p-4">
      <div className="w-full max-w-sm bg-surface rounded-2xl shadow-card p-6">
        <h1 className="text-2xl font-semibold mb-2">Вход в AntiSpend</h1>
        <p className="text-muted text-sm mb-6">
          Введите email — пришлём ссылку для входа.
        </p>

        <form onSubmit={requestLink} className="space-y-3">
          <input
            type="email"
            required
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary"
          />
          <button
            type="submit"
            disabled={loading}
            className="w-full px-4 py-3 rounded-xl bg-primary text-white font-medium disabled:opacity-50"
          >
            {loading ? "Отправляем..." : "Получить ссылку"}
          </button>
        </form>

        {error && <p className="text-danger text-sm mt-3">{error}</p>}

        {devToken && (
          <div className="mt-5 p-3 rounded-xl bg-bg border border-line">
            <p className="text-xs text-muted mb-2">dev-режим: токен получен</p>
            <button
              onClick={consume}
              disabled={loading}
              className="w-full px-4 py-2 rounded-lg bg-accent text-ink font-medium disabled:opacity-50"
            >
              Войти по dev-токену
            </button>
          </div>
        )}
      </div>
    </main>
  );
}