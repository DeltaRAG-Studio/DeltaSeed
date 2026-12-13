import {
  Building2,
  ChevronDown,
  LayoutDashboard,
  LogOut,
  Menu,
  Monitor,
  Moon,
  Settings,
  Sun,
  Users,
  X,
  BarChart3,
} from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";

type NavItem = { to: string; label: string; icon: typeof LayoutDashboard };

export function AppShell() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const { currentUser, activeTenant, tenants, logout, switchTenant } = useAuthStore();
  const { theme, setTheme, locale: pref } = useWorkspaceStore();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [switcherOpen, setSwitcherOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
    setMenuOpen(false);
    setSwitcherOpen(false);
  }, [location.pathname]);

  const navItems: NavItem[] = [
    { to: "/overview", label: t("nav.overview"), icon: LayoutDashboard },
    { to: "/people", label: t("nav.people"), icon: Users },
    { to: "/usage", label: t("nav.usage"), icon: BarChart3 },
    { to: "/settings", label: t("nav.settings"), icon: Settings },
  ];

  const themeIcon = theme === "dark" ? Moon : theme === "light" ? Sun : Monitor;
  const ThemeIcon = themeIcon;

  function cycleTheme() {
    setTheme(theme === "light" ? "dark" : theme === "dark" ? "system" : "light");
  }

  const sidebar = (
    <div className="flex h-full flex-col bg-card">
      <div className="flex h-14 items-center gap-2 px-3">
        <button
          type="button"
          onClick={() => navigate("/overview")}
          className="flex items-center gap-2 rounded-lg px-1.5 py-1 text-left"
        >
          <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-accent-fg">
            <Building2 className="h-4 w-4" />
          </span>
          {!collapsed && <span className="text-sm font-semibold text-fg">StackSprout</span>}
        </button>
        <button
          type="button"
          className="ml-auto hidden rounded-lg p-1.5 text-fg-muted hover:bg-muted hover:text-fg lg:block"
          onClick={() => setCollapsed((v) => !v)}
          aria-label={collapsed ? t("shell.expandSidebar") : t("shell.collapseSidebar")}
        >
          <Menu className="h-4 w-4" />
        </button>
        <button
          type="button"
          className="ml-auto rounded-lg p-1.5 text-fg-muted hover:bg-muted hover:text-fg lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Close"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <button
        type="button"
        onClick={() => setSwitcherOpen((v) => !v)}
        className="mx-2 mb-2 flex items-center gap-2 rounded-xl border border-hairline-strong bg-elevated px-2.5 py-2 text-left hover:border-accent/40"
      >
        <span className="grid h-6 w-6 shrink-0 place-items-center rounded-md bg-muted text-[11px] font-semibold text-fg-secondary">
          {(activeTenant?.name ?? "W").slice(0, 1).toUpperCase()}
        </span>
        {!collapsed && (
          <>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-xs font-medium text-fg">
                {activeTenant?.name ?? t("shell.localWorkspace")}
              </span>
              <span className="block truncate text-[10px] text-fg-muted">
                {activeTenant?.plan ?? ""}
              </span>
            </span>
            <ChevronDown className="h-3.5 w-3.5 shrink-0 text-fg-muted" />
          </>
        )}
      </button>

      {switcherOpen && !collapsed && (
        <div className="mx-2 mb-2 space-y-0.5 rounded-xl border border-hairline-strong bg-elevated p-1">
          {tenants.map((tenant) => (
            <button
              key={tenant.tenant_id}
              type="button"
              onClick={() => void switchTenant(tenant.tenant_id)}
              className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs ${
                tenant.tenant_id === activeTenant?.tenant_id
                  ? "bg-accent/10 text-accent"
                  : "text-fg-secondary hover:bg-muted hover:text-fg"
              }`}
            >
              <span className="truncate">{tenant.name}</span>
            </button>
          ))}
        </div>
      )}

      <nav className="flex-1 space-y-1 overflow-y-auto px-2 py-1.5">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition-colors ${
                isActive
                  ? "bg-accent/10 font-medium text-accent"
                  : "text-fg-secondary hover:bg-muted hover:text-fg"
              }`
            }
            title={collapsed ? item.label : undefined}
          >
            <item.icon className="h-4 w-4 shrink-0" />
            {!collapsed && <span className="truncate">{item.label}</span>}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-hairline px-2 py-2">
        <button
          type="button"
          onClick={cycleTheme}
          className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] text-fg-secondary hover:bg-muted hover:text-fg"
        >
          <ThemeIcon className="h-4 w-4 shrink-0" />
          {!collapsed && (
            <span className="truncate">
              {theme === "dark"
                ? t("shell.themeDark")
                : theme === "light"
                  ? t("shell.themeLight")
                  : t("shell.themeSystem")}
            </span>
          )}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-dvh bg-canvas text-fg">
      <aside
        className={`hidden shrink-0 border-r border-hairline lg:block ${
          collapsed ? "w-[68px]" : "w-60"
        } transition-[width] duration-150`}
      >
        {sidebar}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="absolute inset-0 bg-black/40"
            role="button"
            tabIndex={0}
            onClick={() => setMobileOpen(false)}
            onKeyDown={(e) => e.key === "Escape" && setMobileOpen(false)}
          />
          <div className="absolute left-0 top-0 h-full w-64 border-r border-hairline shadow-2xl">
            {sidebar}
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-hairline bg-canvas/85 px-3 backdrop-blur pt-safe">
          <button
            type="button"
            className="rounded-lg p-1.5 text-fg-muted hover:bg-muted hover:text-fg lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label={t("shell.openMenu")}
          >
            <Menu className="h-4.5 w-4.5" />
          </button>

          <span className="truncate text-sm font-medium text-fg">
            {activeTenant?.name ?? t("shell.localWorkspace")}
          </span>

          <div className="ml-auto flex items-center gap-1.5">
            <Button
              variant="ghost"
              size="sm"
              className="hidden sm:inline-flex"
              onClick={() => setMenuOpen((v) => !v)}
            >
              {currentUser?.username ?? t("shell.localUser")}
              <ChevronDown className="h-3.5 w-3.5" />
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => void logout()}
              title={localize(pref, "退出登录", "Sign out")}
            >
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        </header>

        {menuOpen && (
          <div className="absolute right-3 top-14 z-40 w-56 rounded-xl border border-hairline-strong bg-elevated p-2 shadow-xl">
            <div className="px-2 pb-2 text-xs text-fg-muted">{currentUser?.email}</div>
            <button
              type="button"
              className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs text-fg-secondary hover:bg-muted hover:text-fg"
              onClick={() => navigate("/settings")}
            >
              <Settings className="h-3.5 w-3.5" />
              {t("nav.settings")}
            </button>
            <button
              type="button"
              className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs text-fg-secondary hover:bg-muted hover:text-fg"
              onClick={() => void logout()}
            >
              <LogOut className="h-3.5 w-3.5" />
              {localize(pref, "退出登录", "Sign out")}
            </button>
          </div>
        )}

        <main className="min-w-0 flex-1 px-3 py-4 sm:px-6 sm:py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
