"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "@/lib/i18n";

const TABS = [
  { key: "", label: "nav_home", icon: "🏠" },
  { key: "site", label: "nav_site", icon: "🖥️" },
  { key: "updates", label: "nav_updates", icon: "💬" },
  { key: "inbox", label: "nav_inbox", icon: "📩" },
  { key: "insights", label: "nav_insights", icon: "📊" },
];

/** Bottom tab bar for the day-to-day screens (thumb reach on a phone). */
export function AppNav({ id, badge }: { id: string; badge?: Partial<Record<string, number>> }) {
  const { t } = useI18n();
  const path = usePathname();
  return (
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 border-t border-stone-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
      <ul className="mx-auto grid max-w-lg grid-cols-5">
        {TABS.map((tab) => {
          const href = `/b/${id}${tab.key ? `/${tab.key}` : ""}`;
          const active = tab.key ? path.startsWith(href) : path === href;
          const n = badge?.[tab.key] ?? 0;
          return (
            <li key={tab.key}>
              <Link
                href={href}
                data-testid={`nav-${tab.key || "home"}`}
                aria-current={active ? "page" : undefined}
                className={`tap relative flex flex-col items-center gap-0.5 py-2 text-[11px] ${active ? "font-semibold text-brand-dark" : "text-stone-600"}`}
              >
                <span aria-hidden className="text-lg leading-none">{tab.icon}</span>
                {t(tab.label)}
                {n > 0 && (
                  <span className="absolute right-[22%] top-1 min-w-[18px] rounded-full bg-red-600 px-1 text-center text-[10px] font-bold leading-[18px] text-white">
                    {n > 9 ? "9+" : n}
                  </span>
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
