type Severity = "info" | "success" | "warning" | "danger";

type Insight = {
  id: string;
  type: string;
  title: string;
  description: string;
  severity: Severity;
  meta: Record<string, unknown>;
};

const toneClasses: Record<Severity, string> = {
  info: "border-line",
  success: "border-success/50",
  warning: "border-accent/70",
  danger: "border-danger/70",
};

const dotClasses: Record<Severity, string> = {
  info: "bg-muted",
  success: "bg-success",
  warning: "bg-accent",
  danger: "bg-danger",
};

export function InsightCard({ insight }: { insight: Insight }) {
  return (
    <div
      className={`p-4 rounded-xl bg-surface border ${toneClasses[insight.severity]} shadow-card`}
    >
      <div className="flex items-start gap-3">
        <span
          className={`mt-2 w-2 h-2 rounded-full shrink-0 ${dotClasses[insight.severity]}`}
          aria-hidden
        />
        <div>
          <p className="font-medium">{insight.title}</p>
          <p className="text-sm text-muted mt-1">{insight.description}</p>
        </div>
      </div>
    </div>
  );
}