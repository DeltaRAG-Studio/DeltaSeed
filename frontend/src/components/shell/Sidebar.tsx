import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface SidebarProps {
  /** Desktop collapse state, already resolved against the viewport by the caller. */
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  children: ReactNode;
  className?: string;
}

/**
 * Floating sidebar frame: a rounded card on desktop, a slide-over drawer on mobile.
 *
 * It owns the geometry and the transition only — brand row, navigation and footer are
 * passed as children so a product can compose its own sidebar without forking the frame.
 */
export function Sidebar({
  collapsed,
  mobileOpen,
  onCloseMobile,
  children,
  className,
}: SidebarProps) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/45 backdrop-blur-[2px] md:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={cn(
          "flex h-full shrink-0 flex-col overflow-hidden border border-hairline bg-card/95 backdrop-blur-md shadow-[0_2px_12px_rgba(0,0,0,0.04)] transition-[width,transform] duration-200 dark:shadow-[0_6px_24px_rgba(0,0,0,0.35)]",
          "fixed inset-y-0 left-0 z-50 w-[min(276px,84vw)] rounded-r-2xl border-l-0 pb-safe pt-safe md:static md:inset-auto md:translate-x-0 md:rounded-2xl md:border md:pb-0 md:pt-0",
          mobileOpen ? "translate-x-0" : "-translate-x-[calc(100%+20px)]",
          collapsed ? "md:w-[62px]" : "md:w-[228px]",
          className,
        )}
      >
        {children}
      </aside>
    </>
  );
}
