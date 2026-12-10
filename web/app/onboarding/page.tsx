"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Input, Stepper, ThemeToggle } from "@/components";
import { apiFetch, getToken } from "@/lib/api";
import { track } from "@/lib/analytics";

const TOTAL_STEPS = 3;

export default function OnboardingPage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [step, setStep] = useState(0);
  const [budget, setBudget] = useState("");
  const [goalTitle, setGoalTitle] = useState("");
  const [goalAmount, setGoalAmount] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setReady(true);
  }, [router]);

  useEffect(() => {
    if (ready) void track("onboarding_step_viewed", { step: step + 1 });
  }, [ready, step]);

  async function finish() {
    setLoading(true);
    setError(null);
    try {
      await apiFetch("/me/budget", {
        method: "PUT",
        body: JSON.stringify({
          amount: Number(budget),
          currency: "RUB",
          period: "month",
        }),
      });
      if (goalTitle.trim() && Number(goalAmount) > 0) {
        await apiFetch("/me/goals", {
          method: "POST",
          body: JSON.stringify({
            title: goalTitle.trim(),
            target_amount: Number(goalAmount),
            currency: "RUB",
          }),
        });
      }
      await apiFetch("/me/onboarding/complete", { method: "POST" });
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
      setLoading(false);
    }
  }

  if (!ready) return null;

  return (
    <main className="min-h-dvh flex items-center justify-center p-4 relative">
      <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div>

      <Card className="w-full max-w-md p-6">
        <div className="mb-6">
          <Stepper current={step} total={TOTAL_STEPS} />
          <p className="text-xs text-muted mt-2">
            Шаг {step + 1} из {TOTAL_STEPS}
          </p>
        </div>

        {step === 0 && (
          <div className="space-y-4">
            <div>
              <h1 className="text-2xl font-semibold mb-1">Сколько у тебя в месяц?</h1>
              <p className="text-muted text-sm">
                Стипендия, подработка, помощь — всё вместе. Можно изменить позже.
              </p>
            </div>
            <Input
              type="number"
              inputMode="numeric"
              min="1"
              step="1"
              placeholder="Например, 20000"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              autoFocus
            />
            <Button
              size="lg"
              fullWidth
              disabled={!budget || Number(budget) <= 0}
              onClick={() => setStep(1)}
            >
              Дальше
            </Button>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-4">
            <div>
              <h1 className="text-2xl font-semibold mb-1">На что копишь?</h1>
              <p className="text-muted text-sm">
                Поставь цель — будем показывать прогресс. Можно пропустить.
              </p>
            </div>
            <Input
              type="text"
              placeholder="Поездка, наушники, подушка..."
              value={goalTitle}
              onChange={(e) => setGoalTitle(e.target.value)}
              autoFocus
            />
            <Input
              type="number"
              inputMode="numeric"
              min="1"
              step="1"
              placeholder="Сумма цели, ₽"
              value={goalAmount}
              onChange={(e) => setGoalAmount(e.target.value)}
              disabled={!goalTitle.trim()}
            />
            <div className="flex gap-2">
              <Button variant="ghost" onClick={() => setStep(0)}>
                Назад
              </Button>
              <Button size="lg" fullWidth onClick={() => setStep(2)}>
                {goalTitle.trim() && Number(goalAmount) > 0 ? "Дальше" : "Пропустить"}
              </Button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <div>
              <h1 className="text-2xl font-semibold mb-1">Готово!</h1>
              <p className="text-muted text-sm">
                Вот с чего начнёшь. Всё можно поменять в любой момент.
              </p>
            </div>
            <div className="space-y-2 p-4 rounded-xl bg-bg border border-line">
              <p className="text-sm">
                Бюджет месяца:{" "}
                <span className="font-semibold tabular-nums">
                  {Number(budget).toLocaleString("ru-RU")} ₽
                </span>
              </p>
              {goalTitle.trim() && Number(goalAmount) > 0 ? (
                <p className="text-sm">
                  Цель: <span className="font-semibold">{goalTitle.trim()}</span> на{" "}
                  <span className="font-semibold tabular-nums">
                    {Number(goalAmount).toLocaleString("ru-RU")} ₽
                  </span>
                </p>
              ) : (
                <p className="text-sm text-muted">Цель пока не задана</p>
              )}
            </div>
            <div className="flex gap-2">
              <Button variant="ghost" onClick={() => setStep(1)} disabled={loading}>
                Назад
              </Button>
              <Button size="lg" fullWidth onClick={finish} disabled={loading}>
                {loading ? "Создаём..." : "Начать"}
              </Button>
            </div>
          </div>
        )}

        {error && <p className="text-danger text-sm mt-3">{error}</p>}
      </Card>
    </main>
  );
}