import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { ADMIN_SESSION_COOKIE } from "@/lib/session";
import AdminDashboard from "./Dashboard";

export const dynamic = "force-dynamic";

export default async function AdminPage() {
  const token = (await cookies()).get(ADMIN_SESSION_COOKIE)?.value;
  if (!token) notFound();

  const api = process.env.INTERNAL_API_BASE_URL || process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
  const response = await fetch(`${api}/api/v1/admin/me`, {
    cache: "no-store",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (response.status === 401 || response.status === 404) notFound();
  if (!response.ok) return <main className="p-6 text-danger" role="alert">Не удалось проверить доступ</main>;

  return <AdminDashboard />;
}
