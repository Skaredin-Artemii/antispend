"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const items = [
  { href: "/", label: "Сегодня", icon: "◐" },
  { href: "/goals", label: "Цели", icon: "◯" },
  { href: "/profile", label: "Профиль", icon: "◉" },
];

export function BottomNav() {
  const pathname = usePathname();
  return (
    <nav className="fixed bottom-0 left-0 right-0 z-40 bg-surface border-t border-line">
      <div className="max-w-2xl mx-auto grid grid-cols-2">
        {items.map((item) => {
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center py-2.5 text-xs transition ${
                active ? "text-primary font-medium" : "text-muted"
              }`}
            >
              <span className="text-lg leading-none mb-0.5">{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}