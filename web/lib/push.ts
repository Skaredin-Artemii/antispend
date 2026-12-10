import { apiFetch } from "./api";

function applicationKey(value: string) {
  const padded = value.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(value.length / 4) * 4, "=");
  return Uint8Array.from(atob(padded), (char) => char.charCodeAt(0));
}

export async function subscribePush(): Promise<void> {
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
    throw new Error("Браузер не поддерживает push-уведомления");
  }
  if (await Notification.requestPermission() !== "granted") {
    throw new Error("Разрешите уведомления в настройках браузера");
  }
  const { public_key } = await apiFetch<{ public_key: string }>("/me/push/public-key");
  const registration = await navigator.serviceWorker.getRegistration();
  if (!registration?.active) throw new Error("Обновите страницу для включения push");
  const push = await registration.pushManager.getSubscription() ?? await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: applicationKey(public_key),
  });
  const { endpoint, keys } = push.toJSON();
  await apiFetch<void>("/me/push/subscribe", {
    method: "POST",
    body: JSON.stringify({ endpoint, keys }),
  });
}
