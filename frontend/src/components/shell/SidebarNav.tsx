import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import type { ShellNavItem } from "./types";

export interface SidebarNavProps {
  items: readonly ShellNavItem[];
  collapsed: boolean;
}

/**
 * Primary navigation. Collapsed, a row keeps only its icon and exposes the label as a
 * tooltip; badges collapse into a dot so a live counter stays visible.
 */
export function SidebarNav({ items, collapsed }: SidebarNavProps) {
  const visible = items.filter((item) => !item.hidden);

  return (
    <nav className="flex-1 space-y-1 overflow-y-auto px-2 py-1.5">
      {visible.map((item) => {
        const Icon = item.icon;
        const showDot = Boolean(item.dot || item.badge);
        return (
          <div key={item.to} className={cn("flex items-center", collapsed && "justify-center")}>
            <NavLink
              to={item.to}
              end={item.exact}
              data-testid={item.testId}
              title={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                cn(
                  "relative flex min-w-0 flex-1 items-center gap-2.5 rounded-xl px-2.5 py-2.5 text-[13.5px] font-medium transition-all md:py-2 md:text-[13px]",
                  isActive
                    ? "bg-muted/90 text-fg shadow-2xs"
                    : "text-fg-secondary hover:bg-muted/50 hover:text-fg",
                  collapsed && "justify-center px-0",
                )
              }
            >
              <span className="relative flex shrink-0">
                <Icon className="h-4 w-4 shrink-0" />
                {showDot && collapsed && (
                  <span className="absolute -right-1 -top-1 h-2 w-2 animate-pulse rounded-full bg-delta-reused" />
                )}
              </span>
              {!collapsed && (
                <span className="flex min-w-0 flex-1 items-center justify-between">
                  <span className="truncate">{item.label}</span>
                  {item.badge && (
                    <span className="ml-1.5 inline-flex items-center gap-1 rounded-full bg-delta-reused/15 px-1.5 py-0.5 text-[10px] font-medium text-delta-reused">
                      {item.badge.pulse && (
                        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-delta-reused" />
                      )}
                      {item.badge.count}
                    </span>
                  )}
                </span>
              )}
            </NavLink>
          </div>
        );
      })}
    </nav>
  );
}
