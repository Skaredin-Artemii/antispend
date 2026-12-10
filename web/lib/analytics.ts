import { getToken } from "./api";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

type Events = {
  app_opened: Record<string, never>;
  onboarding_step_viewed: { step: number };
  import_upload_started: { format: "csv" | "xlsx" | "pdf" };
  import_commit_success: { imported: number; auto_categorized: number };
  insights_page_opened: Record<string, never>;
  profile_opened: Record<string, never>;
};

export async function track<T extends keyof Events>(event: T, props?: Events[T]): Promise<void> {
  try {
    const token = getToken();
    if (!token) return;
    await fetch(`${API}/api/v1/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ event, props: props ?? {} }),
      keepalive: true,
    });
  } catch {
    // Analytics cannot interrupt navigation or form submission.
  }
}
