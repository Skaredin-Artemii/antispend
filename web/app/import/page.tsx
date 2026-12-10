"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import { BottomNav, Button, Card, ThemeToggle } from "@/components";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

type Category = {
  id: string;
  slug: string;
  name: string;
  color: string;
  is_default: boolean;
};

type ImportJobOut = {
  id: string;
  status: string;
  original_filename: string;
  mime: string;
  rows_total: number;
  columns: string[];
  rows_preview: Record<string, string>[];
  auto_mapping: {
    date: string | null;
    amount: string | null;
    merchant: string | null;
    note: string | null;
  };
  error: string | null;
};

type ImportCommitResult = {
  imported: number;
  skipped: number;
  errors: string[];
  auto_categorized: number;
};

export default function ImportPage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [ready, setReady] = useState(false);
  const [cats, setCats] = useState<Category[]>([]);
  const [uploading, setUploading] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<ImportJobOut | null>(null);
  const [result, setResult] = useState<ImportCommitResult | null>(null);

  const [dateCol, setDateCol] = useState("");
  const [amountCol, setAmountCol] = useState("");
  const [merchantCol, setMerchantCol] = useState("");
  const [noteCol, setNoteCol] = useState("");
  const [defaultCategoryId, setDefaultCategoryId] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    setReady(true);
    apiFetch<Category[]>("/categories")
      .then(setCats)
      .catch(() => {});
  }, [router]);

  async function uploadFile(file: File) {
    setError(null);
    setResult(null);
    setJob(null);
    setUploading(true);
    try {
      const token = getToken();
      const form = new FormData();
      form.append("file", file);

      const res = await fetch(`${API}/api/v1/me/import/upload`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: form,
      });
      if (!res.ok) {
        throw new Error(await res.text());
      }
      const data: ImportJobOut = await res.json();
      setJob(data);
      setDateCol(data.auto_mapping.date ?? data.columns[0] ?? "");
      setAmountCol(data.auto_mapping.amount ?? data.columns[1] ?? "");
      setMerchantCol(data.auto_mapping.merchant ?? "");
      setNoteCol(data.auto_mapping.note ?? "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка загрузки");
    } finally {
      setUploading(false);
    }
  }

  function onFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (f) uploadFile(f);
  }

  function onDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0];
    if (f) uploadFile(f);
  }

  async function commit() {
    if (!job) return;
    if (!dateCol || !amountCol) {
      setError("Выберите колонку даты и суммы");
      return;
    }
    setCommitting(true);
    setError(null);
    try {
      const defaultCat =
        defaultCategoryId === "__none" ? null : defaultCategoryId || null;

      const data = await apiFetch<ImportCommitResult>(
        `/me/import/${job.id}/commit`,
        {
          method: "POST",
          body: JSON.stringify({
            mapping: {
              date: dateCol,
              amount: amountCol,
              merchant: merchantCol || null,
              note: noteCol || null,
            },
            default_category_id: defaultCat,
          }),
        }
      );
      setResult(data);
      setJob(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка импорта");
    } finally {
      setCommitting(false);
    }
  }

  async function cancelJob() {
    if (!job) return;
    try {
      await fetch(`${API}/api/v1/me/import/${job.id}`, {
        method: "DELETE",
        headers: getToken() ? { Authorization: `Bearer ${getToken()}` } : {},
      });
    } catch {}
    setJob(null);
  }

  function reset() {
    setJob(null);
    setResult(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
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
          <p className="text-muted text-sm">
            <Link href="/profile" className="underline">
              ← Профиль
            </Link>
          </p>
          <h1 className="text-2xl font-semibold">Импорт выписки</h1>
        </div>
        <div className="flex gap-2">
          <ThemeToggle />
          <Button variant="ghost" onClick={logout}>
            Выйти
          </Button>
        </div>
      </header>

      {error && <p className="text-danger text-sm mb-3">{error}</p>}

      {!job && !result && (
        <>
          <Card className="p-6 mb-4">
            <div
              onDrop={onDrop}
              onDragOver={(e) => e.preventDefault()}
              className="border-2 border-dashed border-line rounded-2xl p-8 text-center"
            >
              <p className="font-medium mb-1">Перетащите файл сюда</p>
              <p className="text-sm text-muted mb-4">
                CSV или XLSX, до 10 МБ и 5000 строк
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.xlsx,.xlsm"
                onChange={onFileChange}
                className="hidden"
              />
              <Button
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading}
              >
                {uploading ? "Загружаем..." : "Выбрать файл"}
              </Button>
            </div>
          </Card>

          <Card>
            <div className="p-4 text-sm text-muted space-y-2">
              <p className="font-medium text-ink">Что нужно знать</p>
              <p>· Первая строка файла — заголовки колонок.</p>
              <p>· Даты: 2025-01-15, 15.01.2025, 15/01/2025.</p>
              <p>· Суммы: с точкой или запятой, минус расход тоже подойдёт.</p>
              <p>· Категории подставим автоматически по описанию — если не выбрать вручную.</p>
              <p>· Дубликаты будут пропущены автоматически.</p>
            </div>
          </Card>
        </>
      )}

      {job && (
        <>
          <Card className="p-4 mb-4">
            <p className="font-medium">{job.original_filename}</p>
            <p className="text-sm text-muted mt-1">
              Строк: {job.rows_total} · Колонок: {job.columns.length}
            </p>
          </Card>

          <section className="mb-4">
            <h2 className="font-medium mb-2">Колонки</h2>
            <Card className="p-4 space-y-3">
              <div>
                <label className="text-sm text-muted block mb-1">
                  Дата <span className="text-danger">*</span>
                </label>
                <select
                  value={dateCol}
                  onChange={(e) => setDateCol(e.target.value)}
                  className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary"
                >
                  <option value="">— выберите —</option>
                  {job.columns.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm text-muted block mb-1">
                  Сумма <span className="text-danger">*</span>
                </label>
                <select
                  value={amountCol}
                  onChange={(e) => setAmountCol(e.target.value)}
                  className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary"
                >
                  <option value="">— выберите —</option>
                  {job.columns.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm text-muted block mb-1">
                  Мерчант / описание
                </label>
                <select
                  value={merchantCol}
                  onChange={(e) => setMerchantCol(e.target.value)}
                  className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary"
                >
                  <option value="">— не использовать —</option>
                  {job.columns.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm text-muted block mb-1">Заметка</label>
                <select
                  value={noteCol}
                  onChange={(e) => setNoteCol(e.target.value)}
                  className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary"
                >
                  <option value="">— не использовать —</option>
                  {job.columns.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm text-muted block mb-1">Категория</label>
                <select
                  value={defaultCategoryId}
                  onChange={(e) => setDefaultCategoryId(e.target.value)}
                  className="w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink outline-none focus:border-primary"
                >
                  <option value="">Автоматически (по описанию)</option>
                  <option value="__none">Без категории</option>
                  {cats.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <p className="text-xs text-muted mt-1">
                  {defaultCategoryId === ""
                    ? "Кофе → Еда, такси → Транспорт, аптека → Здоровье и т.д."
                    : defaultCategoryId === "__none"
                    ? "Все строки будут без категории"
                    : "Все строки получат выбранную категорию"}
                </p>
              </div>
            </Card>
          </section>

          <section className="mb-4">
            <h2 className="font-medium mb-2">
              Превью (первые {job.rows_preview.length})
            </h2>
            <Card className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-line">
                    {job.columns.map((c) => (
                      <th
                        key={c}
                        className="text-left px-3 py-2 text-muted font-medium whitespace-nowrap"
                      >
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {job.rows_preview.map((row, i) => (
                    <tr key={i} className="border-b border-line last:border-0">
                      {job.columns.map((c) => (
                        <td key={c} className="px-3 py-2 whitespace-nowrap">
                          {row[c] || "—"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </section>

          <div className="flex gap-2">
            <Button variant="ghost" onClick={cancelJob} disabled={committing}>
              Отмена
            </Button>
            <Button
              fullWidth
              onClick={commit}
              disabled={committing || !dateCol || !amountCol}
            >
              {committing
                ? "Импортируем..."
                : `Импортировать ${job.rows_total} строк`}
            </Button>
          </div>
        </>
      )}

      {result && (
        <Card className="p-6">
          <p className="text-lg font-semibold mb-2">Готово</p>
          <p className="text-sm mb-1">
            Импортировано:{" "}
            <span className="font-semibold tabular-nums">{result.imported}</span>
          </p>
          <p className="text-sm mb-1">
            Пропущено:{" "}
            <span className="font-semibold tabular-nums">{result.skipped}</span>{" "}
            <span className="text-muted">(дубли или ошибки)</span>
          </p>
          {result.auto_categorized > 0 && (
            <p className="text-sm mb-1">
              Категоризировано автоматически:{" "}
              <span className="font-semibold tabular-nums">
                {result.auto_categorized}
              </span>
            </p>
          )}
          {result.errors.length > 0 && (
            <div className="mt-3 p-3 rounded-xl bg-bg border border-line">
              <p className="text-xs text-muted mb-2">Что не удалось разобрать:</p>
              <ul className="text-xs space-y-1">
                {result.errors.map((e, i) => (
                  <li key={i} className="text-danger">
                    · {e}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="flex gap-2 mt-4">
            <Button variant="ghost" onClick={reset}>
              Ещё файл
            </Button>
            <Link href="/" className="flex-1">
              <Button fullWidth>На главную</Button>
            </Link>
          </div>
        </Card>
      )}

      <BottomNav />
    </main>
  );
}