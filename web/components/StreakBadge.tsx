type Props = {
  days: number;
};

export function StreakBadge({ days }: Props) {
  if (days < 2) return null;
  return (
    <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-accent/15 border border-accent/40 text-sm">
      <span aria-hidden>🔥</span>
      <span className="font-medium text-ink tabular-nums">{days} дн. подряд</span>
    </div>
  );
}