import { Suspense, useMemo, useState, type ReactNode } from "react";
import { Outlet } from "react-router-dom";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { CommandPalette } from "./CommandPalette";
import { MobileTabBar } from "./MobileTabBar";
import { NewWorkspaceDialog, type WorkspacePlan } from "./NewWorkspaceDialog";
import { Sidebar } from "./Sidebar";
import { SidebarBrand } from "./SidebarBrand";
import { SidebarNav } from "./SidebarNav";
import { ThemeToggle } from "./ThemeToggle";
import { TopBar } from "./TopBar";
import { UserMenu } from "./UserMenu";
import { WorkspaceSwitcher } from "./WorkspaceSwitcher";
import {
  DEFAULT_SHELL_LABELS,
  type ShellBrand,
  type ShellCommand,
  type ShellLabels,
  type ShellMenuItem,
  type ShellNavItem,
  type ShellTheme,
  type ShellUser,
  type ShellWorkspace,
} from "./types";
import { useShellState } from "./useShellState";

export interface AppShellProps {
  brand: ShellBrand;
  navItems: readonly ShellNavItem[];
  /** Partial overrides merged over the English defaults. */
  labels?: Partial<ShellLabels>;

  user?: ShellUser | null;
  userMenuItems?: readonly ShellMenuItem[];
  /** Second line in the account footer; defaults to the active workspace name. */
  userSubtitle?: string;

  workspaces?: readonly ShellWorkspace[];
  activeWorkspaceId?: string;
  onSwitchWorkspace?: (id: string) => void;
  /** Resolves on success (dialog closes) and rejects to keep the dialog open with the message. */
  onCreateWorkspace?: (name: string, plan: string) => void | Promise<void>;
  workspacePlans?: readonly WorkspacePlan[];

  /** Breadcrumb head. Defaults to the workspace switcher when workspaces are passed. */
  headerLeading?: ReactNode;
  title?: ReactNode;
  headerActions?: ReactNode;

  commands?: readonly ShellCommand[];
  theme?: ShellTheme;
  onThemeChange?: (theme: ShellTheme) => void;

  /** Block rendered above the account footer — install pill, status card, ... */
  sidebarExtra?: ReactNode;
  /** Strip under the top bar — announcements, offline notice, demo banner, ... */
  banner?: ReactNode;

  /** Replaces the router outlet, e.g. when the shell is used outside a route layout. */
  children?: ReactNode;
  storageKey?: string;
  defaultCollapsed?: boolean;
}

/**
 * Application shell: floating sidebar, top bar, content area, mobile tab bar and the
 * ⌘K palette. Everything product-specific arrives through props, so a new SaaS only
 * writes the wiring (nav items, workspaces, menu entries, commands) — never the layout.
 */
export function AppShell({
  brand,
  navItems,
  labels,
  user,
  userMenuItems = [],
  userSubtitle,
  workspaces = [],
  activeWorkspaceId,
  onSwitchWorkspace,
  onCreateWorkspace,
  workspacePlans,
  headerLeading,
  title,
  headerActions,
  commands,
  theme,
  onThemeChange,
  sidebarExtra,
  banner,
  children,
  storageKey,
  defaultCollapsed,
}: AppShellProps) {
  const shell = useShellState({ storageKey, defaultCollapsed });
  const isDesktop = useMediaQuery("(min-width: 768px)", true);
  // A collapsed preference must never squeeze the mobile drawer, which is always full width.
  const collapsed = isDesktop && shell.collapsed;
  const [newWorkspaceOpen, setNewWorkspaceOpen] = useState(false);
  const [creatingWorkspace, setCreatingWorkspace] = useState(false);
  const [createWorkspaceError, setCreateWorkspaceError] = useState<string | null>(null);

  const createWorkspace = async (name: string, plan: string) => {
    if (!onCreateWorkspace) return;
    setCreatingWorkspace(true);
    setCreateWorkspaceError(null);
    try {
      await onCreateWorkspace(name, plan);
      setNewWorkspaceOpen(false);
    } catch (error) {
      setCreateWorkspaceError(error instanceof Error ? error.message : String(error));
    } finally {
      setCreatingWorkspace(false);
    }
  };

  const text = useMemo(() => ({ ...DEFAULT_SHELL_LABELS, ...labels }), [labels]);
  const items = useMemo(() => navItems.filter((item) => !item.hidden), [navItems]);
  const activeWorkspace = workspaces.find((workspace) => workspace.id === activeWorkspaceId);

  const leading =
    headerLeading ??
    (workspaces.length > 0 && onSwitchWorkspace ? (
      <WorkspaceSwitcher
        variant="header"
        workspaces={workspaces}
        activeId={activeWorkspaceId}
        onSelect={onSwitchWorkspace}
        labels={text}
      />
    ) : null);

  const actions = (
    <>
      {theme && onThemeChange && (
        <ThemeToggle theme={theme} onChange={onThemeChange} labels={text} />
      )}
      {headerActions}
    </>
  );

  return (
    <div className="flex h-dvh w-full gap-0 overflow-hidden bg-sidebar/90 p-0 text-fg dark:bg-[#0d0e11] md:gap-2.5 md:p-2.5">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={shell.mobileOpen}
        onCloseMobile={() => shell.setMobileOpen(false)}
      >
        <SidebarBrand
          brand={brand}
          collapsed={collapsed}
          onToggleCollapsed={shell.toggleCollapsed}
          onCloseMobile={() => shell.setMobileOpen(false)}
          labels={text}
        />

        {!collapsed && workspaces.length > 0 && onSwitchWorkspace && (
          <div className="px-2.5 pb-2">
            <WorkspaceSwitcher
              variant="sidebar"
              workspaces={workspaces}
              activeId={activeWorkspaceId}
              onSelect={onSwitchWorkspace}
              onCreate={onCreateWorkspace ? () => setNewWorkspaceOpen(true) : undefined}
              labels={text}
            />
          </div>
        )}

        <SidebarNav items={items} collapsed={collapsed} />

        {sidebarExtra}

        <UserMenu
          user={user}
          subtitle={userSubtitle ?? activeWorkspace?.name}
          items={userMenuItems}
          collapsed={collapsed}
          labels={text}
        />
      </Sidebar>

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden rounded-none border-0 bg-canvas md:rounded-2xl md:border md:border-hairline md:shadow-[0_1px_6px_rgba(0,0,0,0.03)] md:dark:shadow-[0_6px_24px_rgba(0,0,0,0.3)]">
        <TopBar
          onOpenMobile={() => shell.setMobileOpen(true)}
          leading={leading}
          title={title}
          actions={actions}
          onOpenCommand={commands && commands.length > 0 ? () => shell.setCommandOpen(true) : undefined}
          labels={text}
        />

        {banner}

        <main className="min-h-0 flex-1 overflow-auto overscroll-y-contain">
          <ErrorBoundary>
            <Suspense fallback={<PageSkeleton />}>{children ?? <Outlet />}</Suspense>
          </ErrorBoundary>
        </main>

        <MobileTabBar items={items} labels={text} />
      </div>

      {commands && commands.length > 0 && (
        <CommandPalette
          open={shell.commandOpen}
          onOpenChange={shell.setCommandOpen}
          commands={commands}
          labels={text}
        />
      )}

      {onCreateWorkspace && (
        <NewWorkspaceDialog
          open={newWorkspaceOpen}
          onOpenChange={setNewWorkspaceOpen}
          onCreate={createWorkspace}
          plans={workspacePlans}
          pending={creatingWorkspace}
          error={createWorkspaceError}
          labels={text}
        />
      )}
    </div>
  );
}
