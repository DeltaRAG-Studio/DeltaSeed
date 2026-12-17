import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import { UsagePage } from "./UsagePage";

const query = vi.hoisted(() => vi.fn());
vi.mock("@tanstack/react-query", () => ({ useQuery: query }));
vi.mock("@/stores/authStore", () => ({
  useAuthStore: () => ({ activeTenant: { tenant_id: "a" }, currentUser: { user_id: "u", role: "member" } }),
}));
vi.mock("@/i18n", () => ({ useI18n: () => ({ locale: "en", t: (key: string) => key }) }));

it("distinguishes a failed request from zero usage", () => {
  query.mockReturnValue({ isError: true });
  const html = renderToStaticMarkup(<UsagePage />);
  expect(html).toContain("Could not load usage");
  expect(html).not.toContain("Total tokens");
  expect(query.mock.lastCall?.[0].queryKey).toEqual(["usage", "a", "u", 30, "me"]);
});

it.each([8, 30, 90])("offers expansion only for more than eight rows (%i days)", (days) => {
  query.mockReturnValue({ data: {
    totals: { events: days },
    by_day: Array.from({ length: days }, (_, day) => ({ day: String(day), total_tokens: 1 })),
  } });
  const html = renderToStaticMarkup(<UsagePage />);
  expect(html.includes(`Show all ${days}`)).toBe(days > 8);
});

it("exports every day in the response even when the list is collapsed", () => {
  query.mockReturnValue({ data: {
    scope: "me", days: 30, totals: { events: 9 },
    by_day: Array.from({ length: 9 }, (_, i) => ({
      day: `2026-01-0${i + 1}`, prompt_tokens: 10, output_tokens: 2, total_tokens: 12, events: 1,
    })),
  } });
  const html = renderToStaticMarkup(<UsagePage />);
  expect(html).toContain('download="usage-me-30d.csv"');
  const csv = decodeURIComponent(html.match(/charset=utf-8,([^"]+)/)![1]);
  expect(csv.trim().split("\r\n")).toHaveLength(10);
  expect(csv).toContain("2026-01-09,10,2,12,1");
});

it("does not export stale results after a refresh error", () => {
  query.mockReturnValue({ isError: true, data: { totals: { events: 1 }, by_day: [{ day: "2026-01-01" }] } });
  const html = renderToStaticMarkup(<UsagePage />);
  expect(html).toContain("Showing previous results");
  expect(html).not.toContain("download=");
});
