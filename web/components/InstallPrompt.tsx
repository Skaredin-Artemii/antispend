"use client";

import { useEffect, useState } from "react";

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

export function InstallPrompt() {
  const [evt, setEvt] = useState<BeforeInstallPromptEvent | null>(null);
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (localStorage.getItem("install_dismissed") === "1") setHidden(true);
    if (window.matchMedia("(display-mode: standalone)").matches) setHidden(true);

    function onPrompt(e: Event) {
      e.preventDefault();
      setEvt(e as BeforeInstallPromptEvent);
    }
    window.addEventListener("beforeinstallprompt", onPrompt);
    return () => window.removeEventListener("beforeinstallprompt", onPrompt);
  }, []);

  async function install() {
    if (!evt) return;
    await evt.prompt();
    const choice = await evt.userChoice;
    if (choice.outcome === "dismissed") dismiss();
    setEvt(null);
  }

  function dismiss() {
    setHidden(true);
    localStorage.setItem("install_dismissed", "1");
  }

  if (hidden || !evt) return null;

  return (
    <div className="fixed top-3 left-1/2 -translate-x-1/2 z-50 w-[calc(100%-1.5rem)] max-w-sm">
      <div className="bg-surface border border-line rounded-2xl shadow-card p-3 flex items-center gap-3">
        <div className="flex-1">
          <p className="text-sm font-medium">Установить AntiSpend</p>
          <p className="text-xs text-muted">Добавить на главный экран</p>
        </div>
        <button
          onClick={install}
          className="px-3 py-2 rounded-xl bg-primary text-primary-ink text-sm font-medium"
        >
          ОК
        </button>
        <button onClick={dismiss} className="text-muted text-lg leading-none px-1">
          ×
        </button>
      </div>
    </div>
  );
}