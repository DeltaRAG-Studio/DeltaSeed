import { useCallback, useEffect, useState } from "react";
import { useLocation } from "react-router-dom";

const COLLAPSED_STORAGE_KEY = "shell-sidebar-collapsed";

function readCollapsed(storageKey: string, fallback: boolean): boolean {
  try {
    const raw = localStorage.getItem(storageKey);
    if (raw === "true") return true;
    if (raw === "false") return false;
  } catch {
    // Storage can be unavailable (private mode, SSR); fall back to the default.
  }
  return fallback;
}

export interface ShellStateOptions {
  /** localStorage key for the collapsed preference. */
  storageKey?: string;
  defaultCollapsed?: boolean;
  /** Registers the global ⌘K / Ctrl+K shortcut that opens the command palette. */
  enableCommandShortcut?: boolean;
}

/**
 * State every shell needs: collapsed sidebar (persisted), mobile drawer, command palette.
 *
 * Use it when composing the parts by hand; `AppShell` already calls it internally.
 */
export function useShellState({
  storageKey = COLLAPSED_STORAGE_KEY,
  defaultCollapsed = false,
  enableCommandShortcut = true,
}: ShellStateOptions = {}) {
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(() => readCollapsed(storageKey, defaultCollapsed));
  const [mobileOpen, setMobileOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);

  const toggleCollapsed = useCallback(() => {
    setCollapsed((previous) => {
      const next = !previous;
      try {
        localStorage.setItem(storageKey, String(next));
      } catch {
        // Preference simply is not persisted.
      }
      return next;
    });
  }, [storageKey]);

  // A route change must never leave the drawer covering the page the user navigated to.
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!enableCommandShortcut) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [enableCommandShortcut]);

  return {
    collapsed,
    setCollapsed,
    toggleCollapsed,
    mobileOpen,
    setMobileOpen,
    commandOpen,
    setCommandOpen,
  };
}
