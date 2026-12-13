/**
 * Settings kit — the generic, product-agnostic half of the settings area.
 *
 * Every section is a standalone component that can be dropped into another page:
 *
 *   import { ProfileTab, ApiTab, PlatformUsersTab } from "@/components/settings";
 *
 * `SettingsPage` (pages/SettingsPage.tsx) is only the wiring: which tabs exist, which
 * role may open them, and what each one renders.
 */
export { AccessStatusDialog } from "./AccessStatusDialog";
export { AdminUserDialogs } from "./AdminUserDialogs";
export { AdminUsersPanel } from "./AdminUsersPanel";
export { ApiKeyCreateDialog } from "./ApiKeyCreateDialog";
export { ApiTab } from "./ApiTab";
export { ApiToolExamples } from "./ApiToolExamples";
export { AppealContactPicker } from "./AppealContactPicker";
export { AboutTab } from "./AboutTab";
export { IdentityTab } from "./IdentityTab";
export { PlatformPolicyCard } from "./PlatformPolicyCard";
export { PlatformUsersTab } from "./PlatformUsersTab";
export { ProfileAvatarEditor } from "./ProfileAvatarEditor";
export { ProfileTab } from "./ProfileTab";
export { SettingsQueryState } from "./SettingsQueryState";
export { SettingsSaveBar } from "./SettingsSaveBar";
export { TenantWorkspaceDialogs } from "./TenantWorkspaceDialogs";
export { TenantWorkspacePanel } from "./TenantWorkspacePanel";
export { UserAccessControl } from "./UserAccessControl";
export { WorkspaceAccessControl } from "./WorkspaceAccessControl";
export { WorkspaceBillingCard } from "./WorkspaceBillingCard";
export { WorkspaceCard } from "./WorkspaceCard";
export { WorkspaceSsoCard } from "./WorkspaceSsoCard";
export { useAccessModeration } from "./useAccessModeration";
export { useAdminUsers, adminUsersQueryKey, type AdminUsersModel } from "./useAdminUsers";
export { useTenantDirectory, type TenantDirectory } from "./useTenantDirectory";
export {
  allowedSettingsTabs,
  canOpenPlatformUsers,
  isValidSettingsTab,
  settingsTabGate,
  VALID_SETTINGS_TABS,
  type SettingsTabSlug,
} from "./settingsAccess";
export { canDeleteTenant, filterTenants, TENANT_PLANS, type TenantPlan } from "./tenantDirectory";
