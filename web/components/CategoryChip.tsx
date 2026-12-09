"use client";

type Props = {
  name: string;
  color?: string;
  selected?: boolean;
  onClick?: () => void;
};

export function CategoryChip({ name, color, selected, onClick }: Props) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-2 rounded-xl text-sm font-medium border transition ${
        selected
          ? "bg-primary text-primary-ink border-primary"
          : "bg-surface text-ink border-line hover:bg-line/30"
      }`}
    >
      <span
        className="inline-block w-2 h-2 rounded-full mr-2 align-middle"
        style={{ backgroundColor: color || "#6B6862" }}
      />
      {name}
    </button>
  );
}