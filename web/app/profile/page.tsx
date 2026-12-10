"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import { track } from "@/lib/analytics";
import { subscribePush } from "@/lib/push";
import { CategoryBudgets } from "@/components/CategoryBudgets";
import {
  Avatar,
  BottomNav,
  BottomSheet,
  Button,
  Input,
  ThemeToggle,
  Toggle,
} from "@/components";
import { SettingsSection } from "@/components/SettingsSection";
import { useTheme } from "@/lib/theme";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

type Me = {
  id: string;
  email: string;
  display_name: string | null;
  features: string[];
  ai_enabled: boolean;
  onboarding_completed_at: string | null;
};
type Stats = {
  member_since: string;
  transactions_count: number;
  avg_check: number;
  top_category_name: string | null;
  top_category_amount: number | null;
};
type ReminderSettings = { enabled: boolean; hour: number };
type Period = "month" | "year" | "all";

const HOUR_OPTIONS = [8, 10, 12, 14, 16, 18, 20, 22];
const MONTHS_RU = [
  "января",
  "февраля",
  "марта",
  "апреля",
  "мая",
  "июня",
  "июля",
  "августа",
  "сентября",
  "октября",
  "ноября",
  "декабря",
];

function formatMemberSince(iso: string): string {
  const d = new Date(iso);
  return `${d.getDate()} ${MONTHS_RU[d.getMonth()]} ${d.getFullYear()}`;
}

export default function ProfilePage() {
  const router = useRouter();
  const { theme } = useTheme();
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [reminders, setReminders] = useState<ReminderSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);

  const [pushStatus, setPushStatus] = useState("");
  const [pushBusy, setPushBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);

  const [editNameOpen, setEditNameOpen] = useState(false);
  const [nameDraft, setNameDraft] = useState("");

  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    void track("profile_opened");
    setReady(true);
    (async () => {
      try {
        const [meData, statsData, remData] = await Promise.all([
          apiFetch<Me>("/me"),
          apiFetch<Stats>("/me/stats"),
          apiFetch<ReminderSettings>("/me/reminders").catch(() => ({
            enabled: false,
            hour: 20,
          })),
        ]);
        setMe(meData);
        setStats(statsData);
        setReminders(remData);
      } catch (err) {
        if (err instanceof Error && err.message !== "unauthorized")
          setError(err.message);
      }
    })();
  }, [router]);

  async function saveName(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await apiFetch<Me>("/me", {
        method: "PATCH",
        body: JSON.stringify({ display_name: nameDraft.trim() || null }),
      });
      setMe(updated);
      setEditNameOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setSaving(false);
    }
  }

  async function saveReminders(next: ReminderSettings) {
    setReminders(next);
    setError(null);
    try {
      await apiFetch<ReminderSettings>("/me/reminders", {
        method: "PUT",
        body: JSON.stringify(next),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    }
  }

  async function saveAiEnabled(enabled: boolean) {
    setAiBusy(true);
    setError(null);
    try {
      setMe(await apiFetch<Me>("/me", {
        method: "PATCH", body: JSON.stringify({ ai_enabled: enabled }),
      }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось изменить настройку AI");
    } finally {
      setAiBusy(false);
    }
  }

  async function enablePush() {
    setPushBusy(true);
    setPushStatus("");
    setError(null);
    try {
      await subscribePush();
      if (reminders && !reminders.enabled) await saveReminders({ ...reminders, enabled: true });
      setPushStatus("Устройство подписано на push-уведомления");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось включить push");
    } finally {
      setPushBusy(false);
    }
  }

  async function download(format: "csv" | "xlsx", period: Period) {
    const key = `${format}-${period}`;
    setExporting(key);
    setError(null);
    try {
      const token = getToken();
      const res = await fetch(
        `${API}/api/v1/me/export/${format}?period=${period}`,
        {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        }
      );
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const filename =
        res.headers
          .get("Content-Disposition")
          ?.match(/filename="(.+?)"/)?.[1] ?? `antispend.${format}`;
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

  async function deleteAccount() {
    if (deleteConfirm.trim() !== "УДАЛИТЬ") {
      setError('Введите "УДАЛИТЬ", чтобы подтвердить');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const token = getToken();
      const res = await fetch(`${API}/api/v1/me`, {
        method: "DELETE",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok && res.status !== 204) throw new Error(await res.text());
      clearToken();
      router.replace("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
      setSaving(false);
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
        <h1 className="text-2xl font-semibold">Профиль</h1>
        <ThemeToggle />
      </header>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      <section className="mb-4">
        <div className="bg-surface border border-line rounded-2xl shadow-card p-4 flex items-center gap-4">
          <Avatar name={me?.display_name} email={me?.email} size={64} />
          <div className="flex-1 min-w-0">
            <p className="font-semibold truncate">
              {me?.display_name || "Без имени"}
            </p>
            <p className="text-sm text-muted truncate">{me?.email}</p>
            {me?.features?.includes("goals.unlimited") && (
              <p className="text-xs text-success mt-1">✓ Premium бесплатно</p>
            )}
          </div>
          <Button
            variant="ghost"
            onClick={() => {
              setNameDraft(me?.display_name || "");
              setEditNameOpen(true);
            }}
          >
            Изменить
          </Button>
        </div>
      </section>

      {stats && (
        <section className="mb-4">
          <div className="grid grid-cols-2 gap-2">
            <div className="bg-surface border border-line rounded-2xl shadow-card p-4">
              <p className="text-xs text-muted">С нами с</p>
              <p className="font-semibold mt-1">
                {formatMemberSince(stats.member_since)}
              </p>
            </div>
            <div className="bg-surface border border-line rounded-2xl shadow-card p-4">
              <p className="text-xs text-muted">Записано трат</p>
              <p className="font-semibold mt-1 tabular-nums">
                {stats.transactions_count}
              </p>
            </div>
            <div className="bg-surface border border-line rounded-2xl shadow-card p-4">
              <p className="text-xs text-muted">Средний чек</p>
              <p className="font-semibold mt-1 tabular-nums">
                {Math.round(stats.avg_check).toLocaleString("ru-RU")} ₽
              </p>
            </div>
            <div className="bg-surface border border-line rounded-2xl shadow-card p-4">
              <p className="text-xs text-muted">Топ-категория</p>
              <p className="font-semibold mt-1 truncate">
                {stats.top_category_name ?? "—"}
              </p>
              {stats.top_category_amount != null && (
                <p className="text-xs text-muted tabular-nums">
                  {Math.round(stats.top_category_amount).toLocaleString("ru-RU")} ₽
                </p>
              )}
            </div>
          </div>
        </section>
      )}

      <SettingsSection title="Тема" description="Светлая или тёмная.">
        <div className="p-4 flex items-center justify-between">
          <p className="text-sm text-muted">
            Текущая: {theme === "dark" ? "тёмная" : "светлая"}
          </p>
          <ThemeToggle />
        </div>
      </SettingsSection>

      <SettingsSection
        title="Напоминания"
        description="Напомним, если за день нет записанных трат."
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
              disabled={!reminders}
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
              disabled={!reminders?.enabled}
              className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary disabled:opacity-50"
            >
              {HOUR_OPTIONS.map((h) => (
                <option key={h} value={h}>
                  {String(h).padStart(2, "0")}:00
                </option>
              ))}
            </select>
          </div>
          <Button variant="ghost" onClick={enablePush} disabled={pushBusy}>
            Включить push-уведомления
          </Button>
          {pushStatus && <p role="status" className="text-sm text-success">{pushStatus}</p>}
        </div>
      </SettingsSection>

      <CategoryBudgets />

      <SettingsSection title="Импорт выписок">
        <div className="p-4 flex items-center justify-between gap-3">
          <span>AI-категоризация (экспериментально)</span>
          <Toggle checked={!!me?.ai_enabled} onChange={(enabled) => void saveAiEnabled(enabled)}
            disabled={!me || aiBusy} label="AI-категоризация" />
        </div>
      </SettingsSection>

      <SettingsSection title="История" description="Все траты, инсайты и импорт.">
        <div className="p-4 space-y-2">
          <Link href="/reports">
            <Button variant="ghost" fullWidth>
              Открыть все траты
            </Button>
          </Link>
          <Link href="/insights">
            <Button variant="ghost" fullWidth>
              Все инсайты
            </Button>
          </Link>
          <Link href="/import">
            <Button variant="ghost" fullWidth>
              Импорт выписки
            </Button>
          </Link>
        </div>
      </SettingsSection>

      <SettingsSection
        title="Экспорт"
        description="Скачай свои траты в удобном формате."
      >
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

      <SettingsSection
        title="Приватность и данные"
        description="Скачать данные, удалить аккаунт."
      >
        <div className="p-4 space-y-3">
          <Link href="/reports">
            <Button variant="ghost" fullWidth>
              Скачать все траты
            </Button>
          </Link>
          <Button
            variant="danger"
            fullWidth
            onClick={() => {
              setDeleteConfirm("");
              setDeleteOpen(true);
            }}
          >
            Удалить аккаунт
          </Button>
        </div>
      </SettingsSection>

      <SettingsSection title="Выход">
        <div className="p-4">
          <Button variant="ghost" onClick={logout}>
            Выйти из аккаунта
          </Button>
        </div>
      </SettingsSection>

      <BottomSheet
        open={editNameOpen}
        onClose={() => setEditNameOpen(false)}
        title="Ваше имя"
      >
        <form onSubmit={saveName} className="space-y-3">
          <Input
            type="text"
            placeholder="Как к вам обращаться"
            value={nameDraft}
            onChange={(e) => setNameDraft(e.target.value)}
            maxLength={120}
            autoFocus
          />
          <Button type="submit" size="lg" fullWidth disabled={saving}>
            {saving ? "Сохраняем..." : "Сохранить"}
          </Button>
        </form>
      </BottomSheet>

      <BottomSheet
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Удалить аккаунт?"
      >
        <div className="space-y-3">
          <p className="text-sm text-muted">
            Все траты, цели, бюджеты и настройки будут удалены безвозвратно.
            Введите <span className="font-semibold text-ink">УДАЛИТЬ</span> для
            подтверждения.
          </p>
          <Input
            type="text"
            value={deleteConfirm}
            onChange={(e) => setDeleteConfirm(e.target.value)}
            placeholder="УДАЛИТЬ"
          />
          <Button
            variant="danger"
            fullWidth
            onClick={deleteAccount}
            disabled={saving}
          >
            {saving ? "Удаляем..." : "Удалить навсегда"}
          </Button>
        </div>
      </BottomSheet>

      <BottomNav />
    </main>
  );
}