import Link from "next/link";
import { Card } from "@/components";

export default function UnsubscribedPage() {
  return (
    <main className="min-h-dvh grid place-items-center p-4">
      <Card className="max-w-md p-6 space-y-3">
        <h1 className="text-xl font-semibold">Напоминания выключены</h1>
        <p className="text-muted">Их можно снова включить в профиле.</p>
        <Link className="text-primary underline" href="/profile">Открыть профиль</Link>
      </Card>
    </main>
  );
}
