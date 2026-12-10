import { Card } from "./Card";

type Props = {
  title: string;
  description?: string;
  children: React.ReactNode;
};

export function SettingsSection({ title, description, children }: Props) {
  return (
    <section className="mb-4">
      <h2 className="font-medium mb-1">{title}</h2>
      {description && <p className="text-muted text-sm mb-3">{description}</p>}
      <Card>{children}</Card>
    </section>
  );
}