import { PanelLeftClose, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { cn } from "@/lib/utils";
import type { ShellBrand, ShellLabels } from "./types";

export interface SidebarBrandProps {
  brand: ShellBrand;
  collapsed: boolean;
  onToggleCollapsed: () => void;
  onCloseMobile: () => void;
  labels: ShellLabels;
}

/**
 * Brand row. When the sidebar is collapsed the logo expands it instead of navigating,
 * which is the only way back to a full sidebar on a narrow window.
 */
export function SidebarBrand({
  brand,
  collapsed,
  onToggleCollapsed,
  onCloseMobile,
  labels,
}: SidebarBrandProps) {
  const navigate = useNavigate();

  return (
    <div
      className={cn(
        "flex h-13 shrink-0 items-center px-3",
        collapsed ? "justify-center" : "justify-between",
      )}
    >
      <button
        type="button"
        onClick={() => {
          if (collapsed) {
            onToggleCollapsed();
          } else if (brand.homeTo) {
            navigate(brand.homeTo);
          }
        }}
        className={cn(
          "group flex cursor-pointer items-center gap-2.5 rounded-xl text-left transition-colors",
          collapsed && "p-1.5 hover:bg-muted/80",
        )}
        title={collapsed ? labels.expandSidebar : brand.name}
      >
        <span className="shrink-0 transition-transform duration-150 group-hover:scale-105">
          {brand.logo}
        </span>
        {!collapsed && (
          <span className="text-[15px] font-semibold tracking-tight text-fg">{brand.name}</span>
        )}
      </button>

      {!collapsed && (
        <button
          type="button"
          onClick={onToggleCollapsed}
          aria-label={labels.collapseSidebar}
          title={labels.collapseSidebar}
          className="hidden cursor-pointer rounded-lg p-1.5 text-fg-muted transition-colors hover:bg-muted hover:text-fg md:inline-flex"
        >
          <PanelLeftClose className="h-4 w-4" />
        </button>
      )}

      <button
        type="button"
        onClick={onCloseMobile}
        aria-label={labels.closeMenu}
        className="inline-flex cursor-pointer rounded-lg p-2 text-fg-muted transition-colors hover:bg-muted hover:text-fg md:hidden"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}
