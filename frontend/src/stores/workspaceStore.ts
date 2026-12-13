import { create } from "zustand";

export type ThemePreference = "system" | "light" | "dark";
export type LocalePreference = "system" | "zh" | "zh-TW" | "en" | "de" | "fr" | "es" | "ja";

const VALID_LOCALE_PREFS: ReadonlySet<string> = new Set([
  "system",
  "zh",
  "zh-TW",
  "en",
  "de",
  "fr",
  "es",
  "ja",
]);

function getInitialTheme(): ThemePreference {
  try {
    const saved = localStorage.getItem("stacksprout-theme");
    if (saved === "light" || saved === "dark" || saved === "system") return saved;
  } catch {
    // ignore storage errors
  }
  return "system";
}

function getInitialLocale(): LocalePreference {
  try {
    const saved = localStorage.getItem("stacksprout-locale");
    if (saved && VALID_LOCALE_PREFS.has(saved)) return saved as LocalePreference;
  } catch {
    // ignore storage errors
  }
  return "system";
}

export function applyThemeToDom(pref: ThemePreference) {
  const dark =
    pref === "dark" ||
    (pref === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  const themeMeta = document.getElementById("stacksprout-theme-color");
  if (themeMeta) {
    themeMeta.setAttribute("content", dark ? "#0d0e11" : "#f8fafd");
  }
}

/**
 * Appearance preferences only. Layout state (sidebar collapse, drawers, command palette)
 * belongs to the shell kit, which persists it itself — see `useShellState`.
 */
interface WorkspaceState {
  theme: ThemePreference;
  setTheme: (theme: ThemePreference) => void;

  locale: LocalePreference;
  setLocale: (locale: LocalePreference) => void;
}

export const useWorkspaceStore = create<WorkspaceState>((set) => ({
  theme: getInitialTheme(),
  setTheme: (theme) => {
    try {
      localStorage.setItem("stacksprout-theme", theme);
    } catch {
      // ignore storage errors
    }
    applyThemeToDom(theme);
    set({ theme });
  },

  locale: getInitialLocale(),
  setLocale: (locale) => {
    try {
      localStorage.setItem("stacksprout-locale", locale);
    } catch {
      // ignore storage errors
    }
    set({ locale });
  },
}));
