import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { TenantView, UserView } from "@/api/types";
import { translate } from "@/i18n";
import { formatDocumentTitle } from "@/components/layout/PageTitleManager";
import { SettingsPage } from "@/pages/SettingsPage";
import { useAuthStore } from "@/stores/authStore";

// Server rendering reads zustand's initial snapshot, so the hook is replaced by one
// that reads the live store — the same trick the shell tests avoid by passing props.
vi.mock("@/stores/authStore", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/stores/authStore")>();
  const store = actual.useAuthStore;
  type State = ReturnType<typeof store.getState>;
  const useSnapshot = (select?: (state: State) => unknown) => {
    const snapshot = store.getState();
    return select ? select(snapshot) : snapshot;
  };
  return { ...actual, useAuthStore: Object.assign(useSnapshot, store) };
});
import {
  allowedSettingsTabs,
  canOpenPlatformIdentity,
  canOpenPlatformUsers,
  settingsTabGate,
  VALID_SETTINGS_TABS,
} from "./settingsAccess";
import { canDeleteTenant, filterTenants } from "./tenantDirectory";

const admin = { role: "admin" as const };
const tenantAdmin = { role: "member" as const, effective_role: "admin" as const };

function tenant(partial: Partial<TenantView> & Pick<TenantView, "tenant_id" | "name">): TenantView {
  return {
    slug: partial.tenant_id,
    plan: "team",
    created_at: "2026-01-01T00:00:00Z",
    ...partial,
  };
}

function person(partial: Partial<UserView>): UserView {
  return {
    user_id: "usr_1",
    email: "ada@example.com",
    username: "ada",
    role: "member",
    tenant_id: "default",
    tenant_ids: ["default"],
    avatar_color: "#18181b",
    is_active: true,
    permissions: [],
    created_at: "2026-01-01T00:00:00Z",
    ...partial,
  };
}

const initialAuth = useAuthStore.getState();

function render(path: string, features?: string[]): string {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  if (features) client.setQueryData(["system-health"], { features });
  const node: ReactNode = (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/settings/:tab" element={<SettingsPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
  return renderToStaticMarkup(node);
}

describe("settings access", () => {
  afterEach(() => {
    useAuthStore.setState(initialAuth, true);
  });

  it("allows only a real signed-in platform admin to open the users tab", () => {
    expect(canOpenPlatformUsers({ initialized: true, demoMode: false, currentUser: admin })).toBe(true);
    expect(canOpenPlatformUsers({ initialized: true, demoMode: false, currentUser: tenantAdmin })).toBe(false);
    expect(canOpenPlatformUsers({ initialized: true, demoMode: false, currentUser: { role: "member" } })).toBe(false);
    expect(canOpenPlatformUsers({ initialized: true, demoMode: false, currentUser: { role: "viewer" } })).toBe(false);
    expect(canOpenPlatformUsers({ initialized: true, demoMode: false, currentUser: null })).toBe(false);
    expect(canOpenPlatformUsers({ initialized: false, demoMode: false, currentUser: null })).toBe(false);
    expect(canOpenPlatformUsers({ initialized: false, demoMode: false, currentUser: admin })).toBe(false);
    expect(canOpenPlatformUsers({ initialized: true, demoMode: true, currentUser: admin })).toBe(false);
  });

  it("keeps the three personal tabs for everyone and gates the platform tabs", () => {
    const open = { initialized: true, demoMode: false, currentUser: admin };
    const workspace = { initialized: true, demoMode: false, currentUser: tenantAdmin };
    const member = { initialized: true, demoMode: false, currentUser: { role: "member" as const } };
    const demo = { initialized: true, demoMode: true, currentUser: admin };

    expect(allowedSettingsTabs(open)).toEqual([...VALID_SETTINGS_TABS]);
    for (const actor of [workspace, member, demo]) {
      expect(allowedSettingsTabs(actor)).toEqual(["profile", "workspace", "api", "about"]);
      expect(settingsTabGate("users", actor)).toBe("forbidden");
      expect(settingsTabGate("identity", actor)).toBe("forbidden");
    }
    expect(settingsTabGate("users", open)).toBe("allow");
    expect(settingsTabGate("identity", open)).toBe("allow");
    expect(settingsTabGate("api", member)).toBe("allow");
    expect(settingsTabGate("nope", open)).toBe("missing");
    expect(settingsTabGate(undefined, open)).toBe("allow");
  });

  it("gates the identity tab the way the API does", () => {
    expect(canOpenPlatformIdentity({ initialized: true, demoMode: false, currentUser: admin })).toBe(true);
    expect(canOpenPlatformIdentity({ initialized: true, demoMode: false, currentUser: tenantAdmin })).toBe(false);
    expect(canOpenPlatformIdentity({ initialized: true, demoMode: false, currentUser: { role: "member" } })).toBe(false);
    expect(canOpenPlatformIdentity({ initialized: false, demoMode: false, currentUser: admin })).toBe(false);
    expect(canOpenPlatformIdentity({ initialized: true, demoMode: true, currentUser: admin })).toBe(false);
  });

  it("filters tenants and protects the default workspace", () => {
    const rows = [
      tenant({ tenant_id: "default", name: "Acme Core", slug: "default", plan: "personal" }),
      tenant({ tenant_id: "lab", name: "Research Lab", slug: "research-lab", plan: "enterprise" }),
    ];
    expect(filterTenants(rows, "enterprise").map((item) => item.tenant_id)).toEqual(["lab"]);
    expect(filterTenants(rows, "acme").map((item) => item.tenant_id)).toEqual(["default"]);
    expect(canDeleteTenant(rows[0], rows)).toBe(false);
    expect(canDeleteTenant(rows[1], rows)).toBe(true);
    expect(canDeleteTenant(rows[1], [rows[1]])).toBe(false);
  });

  it("uses a specific page title for each settings tab", () => {
    for (const slug of VALID_SETTINGS_TABS) {
      expect(formatDocumentTitle(`/settings/${slug}`, (key) => key)).toMatch(/^settings[.]tab/);
    }
  });

  it("has the tab and member-count labels in every locale", () => {
    for (const locale of ["zh", "zh-TW", "en", "de", "fr", "es", "ja"] as const) {
      expect(translate(locale, "settings.tabWorkspace")).not.toBe("settings.tabWorkspace");
      expect(translate(locale, "rbac.workspaceMembers", { members: 3 })).toContain("3");
      expect(translate(locale, "settings.subtitle")).not.toBe("settings.subtitle");
    }
  });
});

describe("SettingsPage", () => {
  afterEach(() => {
    useAuthStore.setState(initialAuth, true);
  });

  it("shows members the deployment modules and distinguishes loading from an empty list", () => {
    useAuthStore.setState({ initialized: true, demoMode: false, currentUser: person({}) });
    const path = "/settings/about";
    const empty = translate("en", "about.modulesNone");
    expect(render(path)).not.toContain(empty);
    expect(render(path, [])).toContain(empty);
    const html = render(path, ["custom-module"]);
    expect(html).toContain("custom-module");
    expect(html).toContain("Apache-2.0");
    expect(html).toContain("StackSprout/blob/main/CHANGELOG.md");
  });

  it("renders the tab bar and the profile tab", () => {
    useAuthStore.setState({
      initialized: true,
      demoMode: false,
      currentUser: person({ role: "member" }),
      activeTenant: tenant({ tenant_id: "default", name: "Acme Core" }),
    });
    const html = render("/settings/profile");
    expect(html).toContain("Profile</button>");
    expect(html).toContain("Workspace</button>");
    expect(html).toContain("API</button>");
    // The users tab stays out of the markup for a plain member.
    expect(html).not.toContain("Users</button>");
    expect(html).toContain("ada@example.com");
  });

  it("offers the users tab to a platform admin", () => {
    useAuthStore.setState({
      initialized: true,
      demoMode: false,
      currentUser: person({ role: "admin" }),
      activeTenant: tenant({ tenant_id: "default", name: "Acme Core" }),
    });
    expect(render("/settings/users")).toContain("Users</button>");
  });

  it("offers the identity tab to a platform admin and keeps it from a member", () => {
    useAuthStore.setState({
      initialized: true,
      demoMode: false,
      currentUser: person({ role: "admin" }),
      activeTenant: tenant({ tenant_id: "default", name: "Acme Core" }),
    });
    expect(render("/settings/identity")).toContain("Identity</button>");

    useAuthStore.setState({
      initialized: true,
      demoMode: false,
      currentUser: person({ role: "member" }),
      activeTenant: tenant({ tenant_id: "default", name: "Acme Core" }),
    });
    const html = render("/settings/profile");
    expect(html).not.toContain("Identity</button>");
    expect(render("/settings/identity")).toContain("403");
  });

  it("answers 403 for a gated tab and 404 for an unknown one", () => {
    useAuthStore.setState({
      initialized: true,
      demoMode: false,
      currentUser: person({ role: "member" }),
      activeTenant: tenant({ tenant_id: "default", name: "Acme Core" }),
    });
    expect(render("/settings/users")).toContain("403");
    expect(render("/settings/nope")).toContain("404");
  });
});
