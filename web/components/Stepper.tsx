type Props = {
  current: number; // 0-based
  total: number;
};

export function Stepper({ current, total }: Props) {
  return (
    <div className="flex gap-1.5" aria-label={`Шаг ${current + 1} из ${total}`}>
      {Array.from({ length: total }).map((_, i) => (
        <div
          key={i}
          className={`h-1 flex-1 rounded-full transition ${
            i <= current ? "bg-primary" : "bg-line"
          }`}
        />
      ))}
    </div>
  );
}