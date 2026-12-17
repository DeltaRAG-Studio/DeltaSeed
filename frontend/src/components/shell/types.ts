import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** Theme preference the shell cycles through. The kit never touches the DOM itself. */
export type ShellTheme = "system" | "light" | "dark";

export interface ShellBrand {
  /** Product name shown next to the logo. */
  name: string;
  /** Logo node — an `<img>`, an SVG component, anything. */
  logo: ReactNode;
  /** Route the brand row navigates to when the sidebar is expanded. */
  homeTo?: string;
}

export interface ShellNavItem {
  to: string;
  label: string;
  /** Shorter label for the mobile tab bar; falls back to `label`. */
  shortLabel?: string;
  icon: LucideIcon;
  /** Match the path exactly instead of treating it as a prefix. */
  exact?: boolean;
  /** Pill on the right of the row — a live counter, a "beta" chip, ... */
  badge?: { count?: number; pulse?: boolean } | null;
  /** Dot on the icon when the sidebar is collapsed. */
  dot?: boolean;
  hidden?: boolean;
  testId?: string;
}

export interface ShellWorkspace {
  id: string;
  name: string;
  /** Rendered as a small monospace chip, e.g. a plan name. */
  plan?: string;
}

export interface ShellUser {
  name: string;
  email?: string;
  /** Rendered as a small monospace chip next to the name. */
  role?: string;
  avatarUrl?: string;
  /** Background colour of the initials avatar. */
  avatarColor?: string;
  /** Presence dot on the avatar. */
  online?: boolean;
}

export interface ShellMenuItem {
  id: string;
  label: string;
  icon?: LucideIcon;
  onSelect: () => void;
  tone?: "default" | "danger";
  hidden?: boolean;
  separatorBefore?: boolean;
}

export interface ShellCommand {
  id: string;
  label: string;
  /** Group heading; commands with the same group render together. */
  group: string;
  icon?: LucideIcon;
  /** Right-aligned monospace hint, e.g. a shortcut or a locale code. */
  hint?: string;
  /** Extra text cmdk should match against. */
  keywords?: string;
  onSelect: () => void;
}

/**
 * Every string the shell renders for itself. The kit ships English defaults and takes
 * translations from the host app, so it stays independent of any i18n runtime.
 */
export interface ShellLabels {
  openMenu: string;
  closeMenu: string;
  collapseSidebar: string;
  expandSidebar: string;
  quickJump: string;
  search: string;
  workspaces: string;
  newWorkspace: string;
  mobileNavigation: string;
  commandPalette: string;
  noResults: string;
  themeSystem: string;
  themeLight: string;
  themeDark: string;
  localUser: string;
  localWorkspace: string;
  userMenuHint: string;
  /** Title of the new-workspace dialog. */
  createWorkspaceTitle: string;
  createWorkspaceDescription: string;
  workspaceNameLabel: string;
  workspaceNamePlaceholder: string;
  workspacePlanLabel: string;
  cancel: string;
  create: string;
  creating: string;
}

export const DEFAULT_SHELL_LABELS: ShellLabels = {
  openMenu: "Open navigation menu",
  closeMenu: "Close",
  collapseSidebar: "Collapse sidebar",
  expandSidebar: "Expand sidebar",
  quickJump: "Quick jump",
  search: "Search",
  workspaces: "Workspaces",
  newWorkspace: "New workspace",
  mobileNavigation: "Mobile navigation",
  commandPalette: "Command palette",
  noResults: "No results",
  themeSystem: "Theme: system",
  themeLight: "Theme: light",
  themeDark: "Theme: dark",
  localUser: "Local user",
  localWorkspace: "Personal workspace",
  userMenuHint: "Account and workspace settings",
  createWorkspaceTitle: "New workspace",
  createWorkspaceDescription: "Create an isolated workspace for a team or a project.",
  workspaceNameLabel: "Workspace name",
  workspaceNamePlaceholder: "Acme",
  workspacePlanLabel: "Plan",
  cancel: "Cancel",
  create: "Create",
  creating: "Creating...",
};
