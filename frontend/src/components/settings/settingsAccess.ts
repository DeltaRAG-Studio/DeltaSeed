import type { UserView } from "@/api/types";

/**
 * Which settings tabs exist and who may open them.
 *
 * The template ships four tabs. A product adds its own by extending
 * `VALID_SETTINGS_TABS` and the page's tab list — the gate, the URL slug and the
 * document title all read from here.
 */
export const VALID_SETTINGS_TABS = ["profile", "workspace", "api", "users"] as const;

export type SettingsTabSlug = (typeof VALID_SETTINGS_TABS)[number];

export function isValidSettingsTab(value: string | undefined): value is SettingsTabSlug {
  return Boolean(value && (VALID_SETTINGS_TABS as readonly string[]).includes(value));
}

type SettingsActor = {
  initialized: boolean;
  demoMode: boolean;
  currentUser: Pick<UserView, "role" | "effective_role"> | null | undefined;
};

/** Real signed-in platform admins only. Demo, bootstrap, and workspace roles stay out. */
export function canOpenPlatformUsers(input: SettingsActor): boolean {
  return Boolean(input.initialized && !input.demoMode && input.currentUser?.role === "admin");
}

export function allowedSettingsTabs(input: SettingsActor): SettingsTabSlug[] {
  const tabs: SettingsTabSlug[] = ["profile", "workspace", "api"];
  if (canOpenPlatformUsers(input)) tabs.push("users");
  return tabs;
}

/** Same allow / 403 / 404 split the settings page uses for a tab slug. */
export function settingsTabGate(
  tab: string | undefined,
  input: SettingsActor,
): "allow" | "forbidden" | "missing" {
  if (!tab) return "allow";
  if (!isValidSettingsTab(tab)) return "missing";
  return allowedSettingsTabs(input).includes(tab) ? "allow" : "forbidden";
}
