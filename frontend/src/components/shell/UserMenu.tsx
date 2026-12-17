import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { User } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ShellLabels, ShellMenuItem, ShellUser } from "./types";

export interface UserMenuProps {
  user?: ShellUser | null;
  /** Second line under the user name, typically the active workspace. */
  subtitle?: string;
  items: readonly ShellMenuItem[];
  collapsed: boolean;
  labels: ShellLabels;
}

/** Sidebar footer: avatar, identity and the account menu. */
export function UserMenu({ user, subtitle, items, collapsed, labels }: UserMenuProps) {
  const name = user?.name ?? labels.localUser;
  const visible = items.filter((item) => !item.hidden);

  return (
    <div className="border-t border-hairline p-2">
      <DropdownMenu.Root>
        <DropdownMenu.Trigger asChild>
          <button
            type="button"
            title={collapsed ? name : labels.userMenuHint}
            className={cn(
              "flex w-full cursor-pointer items-center gap-2.5 rounded-xl p-1.5 text-left transition-colors hover:bg-muted/70",
              collapsed && "justify-center px-0",
            )}
          >
            <span
              className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white shadow-2xs"
              style={{ backgroundColor: user?.avatarColor ?? "#27272a" }}
            >
              {user?.avatarUrl ? (
                <img
                  src={user.avatarUrl}
                  alt={name}
                  className="h-8 w-8 rounded-full object-cover"
                />
              ) : user ? (
                <span>{name.slice(0, 2).toUpperCase()}</span>
              ) : (
                <User className="h-4 w-4" />
              )}
              {user?.online && (
                <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-card bg-delta-reused" />
              )}
            </span>

            {!collapsed && (
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1.5">
                  <span className="truncate text-[12.5px] font-medium leading-tight text-fg">
                    {name}
                  </span>
                  {user?.role && (
                    <span className="shrink-0 rounded bg-muted px-1 py-0.2 font-mono text-[9.5px] uppercase text-fg-muted">
                      {user.role}
                    </span>
                  )}
                </span>
                <span className="mt-0.5 block truncate text-[10.5px] leading-tight text-fg-muted">
                  {subtitle ?? labels.localWorkspace}
                </span>
              </span>
            )}
          </button>
        </DropdownMenu.Trigger>

        <DropdownMenu.Portal>
          <DropdownMenu.Content
            side="top"
            align="start"
            sideOffset={8}
            className="popover-anim z-50 w-56 space-y-1 rounded-xl border border-hairline-strong bg-elevated p-1.5 shadow-xl"
          >
            <div className="border-b border-hairline px-2 py-1.5">
              <div className="truncate text-xs font-semibold text-fg">{name}</div>
              <div className="truncate text-[10.5px] text-fg-muted">
                {user?.email ?? labels.localWorkspace}
              </div>
            </div>

            {visible.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.id}>
                  {item.separatorBefore && (
                    <DropdownMenu.Separator className="my-1 h-px bg-hairline" />
                  )}
                  <DropdownMenu.Item
                    onSelect={item.onSelect}
                    className={cn(
                      "flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-xs outline-none",
                      item.tone === "danger"
                        ? "text-delta-danger hover:bg-delta-danger/10"
                        : "text-fg hover:bg-muted",
                    )}
                  >
                    {Icon && (
                      <Icon
                        className={cn(
                          "h-3.5 w-3.5",
                          item.tone === "danger" ? "" : "text-fg-muted",
                        )}
                      />
                    )}
                    <span>{item.label}</span>
                  </DropdownMenu.Item>
                </div>
              );
            })}
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
    </div>
  );
}
