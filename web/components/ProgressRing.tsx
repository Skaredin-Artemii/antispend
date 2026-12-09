type Props = {
  value: number; // 0..1
  size?: number;
  stroke?: number;
  tone?: "primary" | "accent" | "danger" | "success";
  children?: React.ReactNode;
};

const toneColors = {
  primary: "rgb(var(--primary))",
  accent: "rgb(var(--accent))",
  danger: "rgb(var(--danger))",
  success: "rgb(var(--success))",
} as const;

export function ProgressRing({
  value,
  size = 72,
  stroke = 8,
  tone = "primary",
  children,
}: Props) {
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const pct = Math.max(0, Math.min(1, value));
  const offset = circumference * (1 - pct);

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="rgb(var(--line))"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={toneColors[tone]}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ transition: "stroke-dashoffset 300ms ease-out" }}
        />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center">
        {children ?? <span className="text-xs font-semibold tabular-nums">{Math.round(pct * 100)}%</span>}
      </div>
    </div>
  );
}