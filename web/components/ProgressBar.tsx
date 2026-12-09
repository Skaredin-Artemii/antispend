type Props = {
  value: number; // 0..1
  tone?: "primary" | "accent" | "danger";
  height?: number;
};

const tones = {
  primary: "bg-primary",
  accent: "bg-accent",
  danger: "bg-danger",
} as const;

export function ProgressBar({ value, tone = "primary", height = 8 }: Props) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div
      className="w-full bg-line rounded-full overflow-hidden"
      style={{ height }}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct)}
    >
      <div className={`h-full ${tones[tone]} transition-all`} style={{ width: `${pct}%` }} />
    </div>
  );
}