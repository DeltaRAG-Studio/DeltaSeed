import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { isValidSettingsTab, type SettingsTabSlug } from "@/components/settings/settingsAccess";
import { useI18n, type MessageKey } from "@/i18n";

const ROUTE_TITLES: Array<[RegExp, MessageKey]> = [
  [/^\/overview/, "nav.overview"],
  [/^\/people$/, "nav.people"],
  [/^\/usage(\/|$)/, "nav.usage"],
  [/^\/legal\/terms$/, "title.legalTerms"],
  [/^\/legal\/privacy$/, "title.legalPrivacy"],
  [/^\/401$/, "error.title401"],
  [/^\/403$/, "error.title403"],
  [/^\/404$/, "error.title404"],
  [/^\/500$/, "error.title500"],
  [/^\/sso$/, "title.login"],
  [/^\/(login)?$/, "title.login"],
];

const SETTINGS_TABS: Record<SettingsTabSlug, MessageKey> = {
  profile: "settings.tabProfile",
  workspace: "settings.tabWorkspace",
  api: "settings.tabApi",
  users: "settings.tabUsers",
  identity: "settings.tabIdentity",
  about: "settings.tabAbout",
};

export function formatDocumentTitle(
  pathname: string,
  t: (key: MessageKey) => string,
): string {
  const key = resolveTitleKey(pathname);
  return key ? `${t(key)} · StackSprout Studio` : "StackSprout Studio";
}

function resolveTitleKey(pathname: string): MessageKey | null {
  const settings = pathname.match(/^\/settings\/([^/]+)/);
  if (settings) return isValidSettingsTab(settings[1]) ? SETTINGS_TABS[settings[1]] : "nav.settings";
  if (pathname === "/settings") return "nav.settings";
  for (const [pattern, key] of ROUTE_TITLES) {
    if (pattern.test(pathname)) return key;
  }
  return null;
}

/**
 * Keeps document.title aligned with the active language and route, so tabs,
 * history entries, and shared links all read correctly.
 */
export function PageTitleManager() {
  const { pathname } = useLocation();
  const { t } = useI18n();

  useEffect(() => {
    document.title = formatDocumentTitle(pathname, t);
  }, [pathname, t]);

  return null;
}
