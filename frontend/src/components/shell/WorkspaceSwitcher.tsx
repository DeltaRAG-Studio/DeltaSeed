import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { Building2, Check, ChevronDown, Plus } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ShellLabels, ShellWorkspace } from "./types";

export interface WorkspaceSwitcherProps {
  workspaces: readonly ShellWorkspace[];
  activeId?: string;
  onSelect: (id: string) => void;
  /** Renders a "new workspace" row when provided. */
  onCreate?: () => void;
  /** `sidebar` is the full-width card; `header` is the compact breadcrumb control. */
  variant?: "sidebar" | "header";
  labels: ShellLabels;
  className?: string;
}

/**
 * Workspace picker. Switching is the caller's job — the component only reports the id,
 * so it works with any tenancy model (membership list, API call, optimistic update).
 */
export function WorkspaceSwitcher({
  workspaces,
  activeId,
  onSelect,
  onCreate,
  variant = "sidebar",
  labels,
  className,
}: WorkspaceSwitcherProps) {
  const active = workspaces.find((workspace) => workspace.id === activeId);
  const name = active?.name ?? labels.localWorkspace;
  const isSidebar = variant === "sidebar";

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          className={cn(
            isSidebar
              ? "flex w-full cursor-pointer items-center justify-between rounded-xl border border-hairline bg-sidebar/70 px-2.5 py-2 text-xs transition-colors hover:border-hairline-strong hover:bg-sidebar"
              : "inline-flex h-8 min-w-0 cursor-pointer items-center gap-1.5 rounded-lg border border-transparent px-1.5 text-fg-secondary transition-colors hover:border-hairline hover:bg-card hover:text-fg sm:h-7 sm:px-2",
            className,
          )}
        >
          <span className="flex min-w-0 items-center gap-2">
            <Building2 className="h-3.5 w-3.5 shrink-0 text-fg-muted" />
            <span
              className={cn(
                "truncate font-medium text-fg",
                !isSidebar && "max-w-[32vw] sm:max-w-[180px]",
              )}
            >
              {name}
            </span>
          </span>
          <ChevronDown
            className={cn("shrink-0 text-fg-muted", isSidebar ? "h-3.5 w-3.5" : "h-3 w-3")}
          />
        </button>
      </DropdownMenu.Trigger>

      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="start"
          sideOffset={6}
          className={cn(
            "popover-anim z-50 rounded-xl border border-hairline-strong bg-elevated p-1.5 shadow-xl",
            isSidebar
              ? "w-[min(220px,calc(100vw-2rem))]"
              : "w-[min(15rem,calc(100vw-1.5rem))]",
          )}
        >
          <div className="px-2 py-1 text-[10px] font-medium uppercase tracking-wider text-fg-muted">
            {labels.workspaces}
          </div>
          {workspaces.map((workspace) => (
            <DropdownMenu.Item
              key={workspace.id}
              onSelect={() => {
                if (workspace.id !== activeId) onSelect(workspace.id);
              }}
              className="flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-xs text-fg outline-none hover:bg-muted"
            >
              <span className="flex min-w-0 items-center gap-1.5">
                <Building2 className="h-3.5 w-3.5 shrink-0 text-fg-muted" />
                <span className="truncate">{workspace.name}</span>
              </span>
              <span className="flex shrink-0 items-center gap-1.5">
                {workspace.plan && (
                  <span className="rounded bg-muted px-1 py-0.2 font-mono text-[9.5px] uppercase text-fg-muted">
                    {workspace.plan}
                  </span>
                )}
                {workspace.id === activeId && (
                  <Check className="h-3.5 w-3.5 shrink-0 text-delta-reused" />
                )}
              </span>
            </DropdownMenu.Item>
          ))}
          {onCreate && (
            <>
              <DropdownMenu.Separator className="my-1 h-px bg-hairline" />
              <DropdownMenu.Item
                onSelect={onCreate}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs font-medium text-fg-secondary outline-none hover:bg-muted hover:text-fg"
              >
                <Plus className="h-3.5 w-3.5" />
                {labels.newWorkspace}
              </DropdownMenu.Item>
            </>
          )}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
