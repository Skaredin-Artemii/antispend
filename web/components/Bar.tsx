import { ProgressBar } from "./ProgressBar";

export function Bar({ label, count, maximum }: { label: string; count: number; maximum: number }) {
  return (
    <li className="space-y-1">
      <div className="flex justify-between gap-2 text-sm"><span>{label}</span><span>{count}</span></div>
      <ProgressBar value={maximum ? count / maximum : 0} />
    </li>
  );
}
