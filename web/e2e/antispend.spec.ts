import { randomUUID } from "node:crypto";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const apiUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
let token: string;

async function createSession(request: APIRequestContext, email = `e2e-${randomUUID()}@example.com`) {
  const requestLink = await request.post(`${apiUrl}/api/v1/auth/magic-link/request`, {
    data: { email },
  });
  expect(requestLink.ok()).toBeTruthy();
  const link = await requestLink.json();
  const consume = await request.post(`${apiUrl}/api/v1/auth/magic-link/consume`, {
    data: { token: link.dev_token },
  });
  expect(consume.ok()).toBeTruthy();
  return (await consume.json()).access_token as string;
}

async function restoreSession(page: Page, jwt = token) {
  await page.context().addCookies([{
    name: "antispend_admin_session", value: jwt,
    url: process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:3000/admin",
    sameSite: "Strict",
  }]);
  await page.addInitScript((accessToken) => localStorage.setItem("token", accessToken), jwt);
}

test.beforeAll(async ({ request }) => {
  token = await createSession(request);
  expect((await request.post(`${apiUrl}/api/v1/me/onboarding/complete`, {
    headers: { Authorization: `Bearer ${token}` },
  })).ok()).toBeTruthy();
});

test("magic-link login and onboarding", async ({ page }) => {
  await page.goto("/login");
  await page.getByPlaceholder("you@example.com").fill(`login-${randomUUID()}@example.com`);
  await page.getByRole("button", { name: "Получить ссылку" }).click();
  await page.getByRole("button", { name: "Войти по dev-токену" }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  await page.getByPlaceholder("Например, 20000").fill("20000");
  await page.getByRole("button", { name: "Дальше" }).click();
  await page.getByRole("button", { name: "Пропустить" }).click();
  await page.getByRole("button", { name: "Начать" }).click();
  await expect(page.getByRole("heading", { name: "Сегодня" })).toBeVisible();
});

test("add an expense", async ({ page }) => {
  await restoreSession(page);
  await page.goto("/");
  const merchant = `Кафе ${randomUUID().slice(0, 6)}`;
  await page.getByRole("button", { name: "Добавить трату", exact: true }).last().click();
  await page.getByPlaceholder("Сумма", { exact: true }).fill("164");
  await page.getByPlaceholder("Мерчант (необязательно)").fill(merchant);
  await page.getByRole("button", { name: "Сохранить" }).click();
  await expect(page.getByText(merchant, { exact: true })).toBeVisible();
});

test("import a CSV statement", async ({ page }) => {
  await restoreSession(page);
  await page.goto("/import");
  await page.locator("input[type=file]").setInputFiles({
    name: "expenses.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(`Date;Debit;Credit;Merchant\n2025-01-10;150;;Кофе ${randomUUID()}\n2025-01-11;;500;Зачисление\n`),
  });
  await expect(page.getByText("Колонки", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Импортировать 2 строк" }).click();
  await expect(page.getByText("Импортировано:", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Импортировать 2 строк" })).toHaveCount(0);
});

test("create and contribute to a goal", async ({ page }) => {
  await restoreSession(page);
  await page.goto("/goals");
  const name = `Поездка ${randomUUID().slice(0, 6)}`;
  await page.getByRole("button", { name: "Создать цель", exact: true }).last().click();
  await page.getByPlaceholder("Например, наушники").fill(name);
  await page.getByPlaceholder("Сумма цели, ₽").fill("800");
  await page.getByRole("button", { name: "Создать", exact: true }).click();
  await expect(page.getByText(name, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Пополнить" }).first().click();
  await page.getByPlaceholder("Сумма, ₽").fill("800");
  await page.getByRole("dialog").getByRole("button", { name: "Пополнить", exact: true }).click();
  await expect(page.getByText("Цель достигнута")).toBeVisible();
});

test("set a category budget", async ({ page }) => {
  await restoreSession(page);
  await page.goto("/profile");
  await page.getByRole("button", { name: "Добавить лимит" }).click();
  const sheet = page.getByRole("dialog");
  await sheet.getByLabel("Категория").selectOption({ label: "Еда" });
  await sheet.getByLabel("Лимит на месяц, ₽").fill("950");
  await sheet.getByRole("button", { name: "Сохранить" }).click();
  await expect(page.getByRole("button", { name: "Изменить лимит" })).toBeVisible();
});

test("normal users see a missing admin page", async ({ page }) => {
  await restoreSession(page);
  const response = await page.goto("/admin");
  expect(response?.status()).toBe(404);
  await expect(page.getByText("This page could not be found.")).toBeVisible();
});


test("administrator can read both funnels", async ({ page, request }) => {
  const adminJwt = await createSession(request, process.env.PLAYWRIGHT_ADMIN_EMAIL || "test@example.com");
  await restoreSession(page, adminJwt);
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Аналитика AntiSpend" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Онбординг за 7 дней" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Импорт за 7 дней" })).toBeVisible();
});
