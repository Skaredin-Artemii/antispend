type Props = {
  name?: string | null;
  email?: string;
  size?: number;
};

function initials(name: string | null | undefined, email?: string): string {
  const src = (name || email || "").trim();
  if (!src) return "?";
  const parts = src.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return src.slice(0, 2).toUpperCase();
}

export function Avatar({ name, email, size = 64 }: Props) {
  return (
    <div
      className="rounded-full bg-primary text-primary-ink flex items-center justify-center font-semibold"
      style={{ width: size, height: size, fontSize: size * 0.36 }}
      aria-label={name || email || "Профиль"}
    >
      {initials(name, email)}
    </div>
  );
}