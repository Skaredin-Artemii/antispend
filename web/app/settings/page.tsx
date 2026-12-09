"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import { BottomNav, Button, ThemeToggle, Toggle } from "@/components";
import { SettingsSection } from "@/components/SettingsSection";
import { useTheme } from "@/lib/theme";
import Link from "next/link";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

type Period = "month" | "year" | "all";
type ReminderSettings = { enabled: boolean; hour: number };

const HOUR_OPTIONS = [8, 10, 12, 14, 16, 18, 20, 22];

export default function SettingsPage() {
  const router = useRouter();
  const { theme } = useTheme();
  const [ready, setReady] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [me, setMe] = useState<{ email: string } | null>(null);
  const [reminders, setReminders] = useState<ReminderSettings | null>(null);
  const [remindersSaving, setRemindersSaving] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    setReady(true);
    apiFetch<{ email: string }>("/me").then(setMe).catch(() => {});
    apiFetch<ReminderSettings>("/me/reminders")
      .then(setReminders)
      .catch(() => setReminders({ enabled: false, hour: 20 }));
  }, [router]);

  async function saveReminders(next: ReminderSettings) {
    setReminders(next);
    setRemindersSaving(true);
    setError(null);
    try {
      await apiFetch<ReminderSettings>("/me/reminders", {
        method: "PUT",
        body: JSON.stringify(next),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setRemindersSaving(false);
    }
  }

  async function download(format: "csv" | "xlsx", period: Period) {
    const key = `${format}-${period}`;
    setExporting(key);
    setError(null);
    try {
      const token = getToken();
      const res = await fetch(`${API}/api/v1/me/export/${format}?period=${period}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(await res.text());

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const filename =
        res.headers.get("Content-Disposition")?.match(/filename="(.+?)"/)?.[1] ??
        `antispend.${format}`;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setExporting(null);
    }
  }

  function logout() {
    clearToken();
    router.push("/login");
  }

  if (!ready) return null;

  return (
    <main className="min-h-dvh max-w-2xl mx-auto p-4 pb-32">
      <header className="flex items-center justify-between mb-6">
        <div>
          <p className="text-muted text-sm">{me?.email ?? "Профиль"}</p>
          <h1 className="text-2xl font-semibold">Настройки</h1>
        </div>
      </header>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      <SettingsSection title="Тема" description="Светлая или тёмная.">
        <div className="p-4 flex items-center justify-between">
          <p className="text-sm text-muted">Текущая: {theme === "dark" ? "тёмная" : "светлая"}</p>
          <ThemeToggle />
        </div>
      </SettingsSection>

      <SettingsSection
        title="Напоминания"
        description="Покажем баннер, если днём нет записанных трат."
      >
        <div className="p-4 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium">Напоминать</p>
              <p className="text-xs text-muted mt-0.5">
                {reminders?.enabled ? "Включено" : "Выключено"}
              </p>
            </div>
            <Toggle
              checked={!!reminders?.enabled}
              onChange={(v) =>
                reminders && saveReminders({ ...reminders, enabled: v })
              }
              disabled={remindersSaving || !reminders}
              label="Включить напоминания"
            />
          </div>

          <div>
            <p className="text-sm text-muted mb-2">Время</p>
            <select
              value={reminders?.hour ?? 20}
              onChange={(e) =>
                reminders &&
                saveReminders({ ...reminders, hour: Number(e.target.value) })
              }
              disabled={!reminders?.enabled || remindersSaving}
              className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary disabled:opacity-50"
            >
              {HOUR_OPTIONS.map((h) => (
                <option key={h} value={h}>
                  {String(h).padStart(2, "0")}:00
                </option>
              ))}
            </select>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Экспорт" description="Скачай свои траты в удобном формате.">
        <div className="p-4 space-y-3">
          <div>
            <p className="text-xs text-muted mb-2">Этот месяц</p>
            <div className="flex gap-2">
              <Button
                variant="ghost"
                fullWidth
                disabled={exporting !== null}
                onClick={() => download("csv", "month")}
              >
                {exporting === "csv-month" ? "..." : "CSV"}
              </Button>
              <Button
                variant="ghost"
                fullWidth
                disabled={exporting !== null}
                onClick={() => download("xlsx", "month")}
              >
                {exporting === "xlsx-month" ? "..." : "XLSX"}
              </Button>
            </div>
          </div>
          <div>
            <p className="text-xs text-muted mb-2">Этот год</p>
            <div className="flex gap-2">
              <Button
                variant="ghost"
                fullWidth
                disabled={exporting !== null}
                onClick={() => download("csv", "year")}
              >
                {exporting === "csv-year" ? "..." : "CSV"}
              </Button>
              <Button
                variant="ghost"
                fullWidth
                disabled={exporting !== null}
                onClick={() => download("xlsx", "year")}
              >
                {exporting === "xlsx-year" ? "..." : "XLSX"}
              </Button>
            </div>
          </div>
          <div>
            <p className="text-xs text-muted mb-2">Всё время</p>
            <div className="flex gap-2">
              <Button
                variant="ghost"
                fullWidth
                disabled={exporting !== null}
                onClick={() => download("csv", "all")}
              >
                {exporting === "csv-all" ? "..." : "CSV"}
              </Button>
              <Button
                variant="ghost"
                fullWidth
                disabled={exporting !== null}
                onClick={() => download("xlsx", "all")}
              >
                {exporting === "xlsx-all" ? "..." : "XLSX"}
              </Button>
            </div>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Аккаунт">
        <div className="p-4">
          <p className="text-sm text-muted mb-3">
            Вы вошли как <span className="text-ink font-medium">{me?.email}</span>
          </p>
          <Button variant="danger" onClick={logout}>
            Выйти
          </Button>
        </div>
      
      <SettingsSection title="История" description="Полный список трат с фильтрами.">
        <div className="p-4">
            <Link href="/reports">
                <Button variant="ghost" fullWidth>
                    Открыть все траты
                </Button>
            </Link>
        </div>
      </SettingsSection>

      <BottomNav />
    </main>
  );
}