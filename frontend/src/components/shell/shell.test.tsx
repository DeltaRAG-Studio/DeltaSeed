import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { Activity, Settings2, Users } from "lucide-react";
import { AppShell } from "./AppShell";
import type { ShellNavItem } from "./types";

const navItems: ShellNavItem[] = [
  { to: "/overview", label: "Overview", shortLabel: "Home", icon: Activity, exact: true },
  { to: "/people", label: "People", icon: Users, exact: true },
  { to: "/settings", label: "Settings", icon: Settings2, hidden: true },
];

const workspaces = [
  { id: "t1", name: "Acme", plan: "team" },
  { id: "t2", name: "Globex", plan: "enterprise" },
];

function render(props: Partial<React.ComponentProps<typeof AppShell>> = {}) {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={["/overview"]}>
      <AppShell
        brand={{ name: "Acme Cloud", logo: <span data-testid="logo" />, homeTo: "/overview" }}
        navItems={navItems}
        user={{ name: "ada", email: "ada@example.com", role: "admin", online: true }}
        userMenuItems={[{ id: "sign-out", label: "Sign out", tone: "danger", onSelect: () => {} }]}
        workspaces={workspaces}
        activeWorkspaceId="t1"
        onSwitchWorkspace={() => {}}
        title="Overview"
        commands={[{ id: "nav", label: "Overview", group: "Navigation", onSelect: () => {} }]}
        {...props}
      />
    </MemoryRouter>,
  );
}

describe("AppShell", () => {
  it("renders the brand, navigation, active workspace and account footer", () => {
    const html = render();
    expect(html).toContain("Acme Cloud");
    expect(html).toContain("Overview");
    expect(html).toContain("People");
    // The active workspace appears in both the sidebar card and the header breadcrumb.
    expect(html.match(/Acme/g)?.length).toBeGreaterThanOrEqual(2);
    expect(html).toContain(">ada<");
    expect(html).toContain("admin");
    // Radix renders menu content only once opened, so the address stays out of the SSR markup.
    expect(html).not.toContain("ada@example.com");
    // The ⌘K trigger only renders when commands are supplied.
    expect(html).toContain("⌘K");
  });

  it("omits hidden navigation items", () => {
    const html = render();
    expect(html).not.toContain(">Settings<");
  });

  it("keeps icons but drops labels when the sidebar is collapsed", () => {
    const html = render({ defaultCollapsed: true });
    // The sidebar row keeps only its icon; the mobile tab bar still shows the label.
    expect(html).not.toContain('class="truncate">People<');
    expect(html).toContain('title="People"');
    expect(html).toContain('title="Expand sidebar"');
    expect(html).not.toContain(">Acme Cloud<");
  });

  it("renders a mobile tab bar that uses the short labels", () => {
    const html = render();
    expect(html).toContain('aria-label="Mobile navigation"');
    expect(html).toContain("Home");
  });

  it("hides the command trigger when no commands are provided", () => {
    const html = render({ commands: undefined });
    expect(html).not.toContain("⌘K");
  });
});
