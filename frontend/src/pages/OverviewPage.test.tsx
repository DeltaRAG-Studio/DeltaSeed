import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import { OverviewPage } from "./OverviewPage";

const state = vi.hoisted(() => ({ mounted: false, role: "member" }));

vi.mock("@tanstack/react-query", () => ({
  useQuery: ({ queryKey }: { queryKey: string[] }) => queryKey[0] === "system-health"
    ? { data: { features: state.mounted ? ["agent_example"] : [] } }
    : { data: [] },
  useMutation: () => ({}),
  useQueryClient: () => ({}),
}));
vi.mock("@/stores/authStore", () => ({
  useAuthStore: () => ({
    activeTenant: { tenant_id: "workspace-a" },
    currentUser: { role: state.role, username: "Agent user" },
    tenants: [],
  }),
}));
vi.mock("@/i18n", () => ({ useI18n: () => ({ locale: "en" }) }));

it.each([
  { mounted: true, role: "member", visible: true },
  { mounted: false, role: "member", visible: false },
  { mounted: true, role: "viewer", visible: false },
])("shows the mounted example only to eligible workspace roles (%j)", ({ mounted, role, visible }) => {
  state.mounted = mounted;
  state.role = role;
  const html = renderToStaticMarkup(<MemoryRouter><OverviewPage /></MemoryRouter>);
  expect(html.includes("Text to analyze")).toBe(visible);
});
