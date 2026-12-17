/**
 * Application shell kit.
 *
 * `AppShell` is the prewired composition; every part below it is a controlled component
 * that can be used on its own. Nothing here fetches data or knows about the product:
 * labels, navigation, workspaces, menu entries and commands all arrive as props.
 *
 * ```tsx
 * import { AppShell, type ShellNavItem } from "@/components/shell";
 *
 * const navItems: ShellNavItem[] = [
 *   { to: "/overview", label: "Overview", icon: LayoutDashboard, exact: true },
 *   { to: "/settings", label: "Settings", icon: Settings },
 * ];
 *
 * <AppShell
 *   brand={{ name: "Acme", logo: <BrandLogo className="h-7 w-7" />, homeTo: "/overview" }}
 *   navItems={navItems}
 *   user={{ name: "ada", email: "ada@example.com", role: "admin", online: true }}
 *   workspaces={workspaces}
 *   activeWorkspaceId={activeTenant?.tenant_id}
 *   onSwitchWorkspace={(id) => switchTenant(id)}
 *   userMenuItems={[{ id: "sign-out", label: "Sign out", tone: "danger", onSelect: logout }]}
 *   commands={commands}
 *   theme={theme}
 *   onThemeChange={setTheme}
 *   title="Overview"
 * />
 * ```
 *
 * Composing by hand — for a shell that needs a slot the prewired one does not expose:
 *
 * ```tsx
 * const shell = useShellState();
 * <Sidebar collapsed={collapsed} mobileOpen={shell.mobileOpen} onCloseMobile={...}>
 *   <SidebarBrand brand={brand} collapsed={collapsed} ... />
 *   <SidebarNav items={navItems} collapsed={collapsed} />
 *   <UserMenu user={user} items={menuItems} collapsed={collapsed} labels={labels} />
 * </Sidebar>
 * ```
 */

export { AppShell, type AppShellProps } from "./AppShell";
export { CommandPalette, type CommandPaletteProps } from "./CommandPalette";
export { MobileTabBar, type MobileTabBarProps } from "./MobileTabBar";
export {
  NewWorkspaceDialog,
  type NewWorkspaceDialogProps,
  type WorkspacePlan,
} from "./NewWorkspaceDialog";
export { Sidebar, type SidebarProps } from "./Sidebar";
export { SidebarBrand, type SidebarBrandProps } from "./SidebarBrand";
export { SidebarNav, type SidebarNavProps } from "./SidebarNav";
export { ThemeToggle, type ThemeToggleProps } from "./ThemeToggle";
export { TopBar, type TopBarProps } from "./TopBar";
export { UserMenu, type UserMenuProps } from "./UserMenu";
export { WorkspaceSwitcher, type WorkspaceSwitcherProps } from "./WorkspaceSwitcher";
export { useShellState, type ShellStateOptions } from "./useShellState";
export {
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
