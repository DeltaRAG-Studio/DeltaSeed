import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import type { ShellLabels, ShellNavItem } from "./types";

export interface MobileTabBarProps {
  items: readonly ShellNavItem[];
  labels: ShellLabels;
}

/** Bottom tab bar shown on small screens, so the primary routes stay one thumb away. */
export function MobileTabBar({ items, labels }: MobileTabBarProps) {
  const visible = items.filter((item) => !item.hidden);
  if (visible.length === 0) return null;

  return (
    <nav
      aria-label={labels.mobileNavigation}
      className="shrink-0 border-t border-hairline bg-card/95 backdrop-blur-md pb-safe md:hidden"
    >
      <div
        className="grid items-center px-1 py-1"
        style={{ gridTemplateColumns: `repeat(${visible.length}, minmax(0, 1fr))` }}
      >
        {visible.map((item) => {
          const Icon = item.icon;
          const showDot = Boolean(item.dot || item.badge);
          return (
            <NavLink
              key={`mobile-${item.to}`}
              to={item.to}
              end={item.exact}
              className={({ isActive }) =>
                cn(
                  "relative flex flex-col items-center justify-center gap-0.5 rounded-xl px-0.5 py-1.5 text-[10px] font-medium transition-colors",
                  isActive ? "text-fg" : "text-fg-muted hover:text-fg-secondary",
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={cn(
                      "relative flex h-6 w-10 items-center justify-center rounded-full transition-colors",
                      isActive && "bg-muted",
                    )}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    {showDot && (
                      <span className="absolute right-1.5 top-0.5 h-2 w-2 animate-pulse rounded-full bg-delta-reused" />
                    )}
                  </span>
                  <span className="max-w-full truncate leading-tight">
                    {item.shortLabel ?? item.label}
                  </span>
                </>
              )}
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}
