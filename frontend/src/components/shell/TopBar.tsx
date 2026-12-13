import { Command as CommandIcon, Menu, Search } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/primitives";
import type { ShellLabels } from "./types";

export interface TopBarProps {
  onOpenMobile: () => void;
  /** Breadcrumb head — typically a workspace or scope switcher. */
  leading?: ReactNode;
  /** Page name rendered after the separator. */
  title?: ReactNode;
  /** Right-hand controls: locale, theme, primary action, ... */
  actions?: ReactNode;
  /** Renders the ⌘K trigger when provided. */
  onOpenCommand?: () => void;
  labels: ShellLabels;
}

/** 48px bar above the content area: drawer trigger, breadcrumb and global actions. */
export function TopBar({
  onOpenMobile,
  leading,
  title,
  actions,
  onOpenCommand,
  labels,
}: TopBarProps) {
  return (
    <header className="shrink-0 border-b border-hairline bg-canvas/85 backdrop-blur-md pt-safe">
      <div className="flex h-12 items-center justify-between gap-1.5 px-2.5 sm:gap-2 sm:px-4">
        <div className="flex min-w-0 items-center gap-1 text-xs sm:gap-1.5">
          <button
            type="button"
            onClick={onOpenMobile}
            aria-label={labels.openMenu}
            className="inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg text-fg-secondary transition-colors hover:bg-muted hover:text-fg md:hidden"
          >
            <Menu className="h-4 w-4" />
          </button>

          {leading}

          {title && (
            <>
              <span className="hidden shrink-0 text-fg-muted/50 sm:inline">/</span>
              <span className="sr-only sm:not-sr-only sm:truncate sm:font-medium sm:text-fg">
                {title}
              </span>
            </>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
          {onOpenCommand && (
            <>
              <Button
                variant="ghost"
                size="icon"
                onClick={onOpenCommand}
                aria-label={labels.search}
                title={labels.search}
                className="inline-flex h-8 w-8 rounded-lg sm:hidden"
              >
                <Search className="h-3.5 w-3.5" />
              </Button>

              <button
                type="button"
                onClick={onOpenCommand}
                className="hidden h-7 cursor-pointer items-center gap-2 rounded-lg border border-hairline bg-card px-2.5 text-xs text-fg-muted transition-colors hover:border-hairline-strong hover:text-fg sm:flex"
              >
                <CommandIcon className="h-3 w-3" />
                <span>{labels.quickJump}</span>
                <kbd className="rounded border border-hairline bg-sidebar px-1 font-mono text-[10px]">
                  ⌘K
                </kbd>
              </button>
            </>
          )}

          {actions}
        </div>
      </div>
    </header>
  );
}
