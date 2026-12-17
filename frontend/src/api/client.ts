import type {
  AuthProviders,
  AuthStatusResponse,
  ChatConversation,
  IdentityConfig,
  IdentityConfigUpdate,
  JoinLink,
  JoinLinkPreview,
  PeopleDirectory,
  PublicProfile,
  InfrastructureItem,
  ApiKeyScope,
  ApiKeyView,
  UsageSummary,
  PasskeyCreationOptions,
  PasskeyRequestOptions,
  PasskeyVerifyPayload,
  SystemHealth,
  TenantView,
  UpdateCheckResult,
  UserRole,
  UserView,
  WorkspaceInviteResult,
  WorkspaceBillingView,
  WorkspaceSsoSettings,
} from "./types";

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, message: string, detail: unknown = message) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

let unauthorizedHandler: (() => void) | null = null;
export function registerUnauthorizedHandler(fn: () => void) {
  unauthorizedHandler = fn;
}

function formatApiDetail(detail: unknown): string {
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const message = (detail as { message?: unknown }).message;
    if (typeof message === "string" && message.trim()) return message;
  }
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const rec = item as { loc?: unknown[]; msg?: unknown };
          const msg =
            typeof rec.msg === "string" ? rec.msg.replace(/^Value error,\s*/i, "") : "";
          const field = Array.isArray(rec.loc)
            ? rec.loc.filter((seg) => seg !== "body").join(".")
            : "";
          if (msg && field) return `${field}: ${msg}`;
          if (msg) return msg;
        }
        return "";
      })
      .filter(Boolean);
    if (parts.length > 0) return parts.join("; ");
  }
  return JSON.stringify(detail);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    let detail: unknown;
    try {
      const raw = await res.text();
      if (raw) {
        try {
          const data = JSON.parse(raw);
          if (data?.detail) {
            detail = data.detail;
            msg = formatApiDetail(data.detail);
          } else {
            msg = raw;
          }
        } catch {
          msg = raw;
        }
      }
    } catch {
      // keep default HTTP status message
    }
    const accessBlocked = res.status === 403 && detail && typeof detail === "object"
      && (detail as { code?: unknown }).code === "access_blocked";
    if ((res.status === 401 || accessBlocked) && !path.startsWith("/api/v1/auth/") && unauthorizedHandler) {
      unauthorizedHandler();
    }
    throw new ApiError(res.status, msg, detail);
  }
  return (await res.json()) as T;
}

function workspaceSsoPath(tenantId: string) {
  return `/api/v1/tenants/${encodeURIComponent(tenantId)}/sso`;
}

function workspaceBillingPath(tenantId: string) {
  return `/api/v1/tenants/${encodeURIComponent(tenantId)}/billing`;
}

function workspaceApiKeysPath(workspaceId: string) {
  return `/api/v1/workspaces/${encodeURIComponent(workspaceId)}/api-keys`;
}

export const api = {
  // System
  getHealth: (probe = false) =>
    request<SystemHealth>(`/api/v1/system/health?probe=${probe ? "true" : "false"}`),

  getInfrastructure: (adminToken?: string) =>
    request<InfrastructureItem[]>("/api/v1/system/infrastructure", {
      headers: adminToken ? { "X-DeltaSeed-Admin-Token": adminToken } : undefined,
    }),

  getPolicy: () =>
    request<{
      allow_open_signup: boolean;
      default_signup_role: string;
      min_password_length: number;
      session_ttl_hours: number;
      allowed_email_domains: string[];
      allow_workspace_creation: boolean;
    }>("/api/v1/system/policy"),

  updatePolicy: (payload: {
    allow_open_signup?: boolean;
    default_signup_role?: "member" | "viewer" | "pending";
    min_password_length?: number;
    session_ttl_hours?: number;
    allowed_email_domains?: string[];
    allow_workspace_creation?: boolean;
  }) =>
    request<Record<string, unknown>>("/api/v1/system/policy", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getRepositoryInfo: () => request<{ repo_url: string; stars: number | null }>("/api/v1/system/repository"),
  checkUpdate: () => request<UpdateCheckResult>("/api/v1/system/check-update"),

  // Multi-Tenant Auth & RBAC
  getAuthStatus: () => request<AuthStatusResponse>("/api/v1/auth/status"),

  acceptOAuthTerms: (termsVersion: string) =>
    request<{ ok: boolean }>("/api/v1/auth/terms", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accept_terms: true, terms_version: termsVersion }),
    }),

  demoLogin: () =>
    request<{ user: UserView; token: string; demo_mode: boolean }>("/api/v1/auth/demo-login", {
      method: "POST",
    }),

  register: (payload: {
    email: string;
    username: string;
    password: string;
    tenant_name?: string;
    invite_token?: string;
    join_token?: string;
    accept_terms?: boolean;
    terms_version?: string;
  }, bootstrapToken?: string) =>
    request<{ user: UserView; token: string; verification_required?: boolean }>("/api/v1/auth/register", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(bootstrapToken ? { "X-DeltaSeed-Bootstrap-Token": bootstrapToken } : {}),
      },
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string; remember_me?: boolean }) =>
    request<{ user: UserView; token: string }>("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  logout: () => request<{ ok: boolean }>("/api/v1/auth/logout", { method: "POST" }),

  switchTenant: (tenantId: string) =>
    request<{ active_tenant: TenantView }>("/api/v1/auth/switch-tenant", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tenant_id: tenantId }),
    }),

  updateProfile: (payload: {
    username?: string;
    bio?: string;
    title?: string;
    avatar_color?: string;
    avatar_url?: string;
    profile_visibility?: "public" | "private";
    people_enabled?: boolean;
  }) =>
    request<{ user: UserView }>("/api/v1/auth/profile", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  uploadAvatar: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<{ user: UserView; avatar_url: string }>("/api/v1/auth/profile/avatar", {
      method: "POST",
      body: fd,
    });
  },

  changePassword: (payload: {
    current_password: string;
    new_password: string;
    revoke_other_sessions?: boolean;
  }) =>
    request<{ ok: boolean; revoked_sessions: number }>("/api/v1/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getAuthProviders: () => request<AuthProviders>("/api/v1/auth/providers"),

  sendPasswordReset: (account: string) =>
    request<{ ok: boolean; cooldown: number }>("/api/v1/auth/password-reset/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ account }),
    }),

  confirmPasswordReset: (payload: { account: string; code: string; new_password?: string }) =>
    request<{ user: UserView; token: string }>("/api/v1/auth/password-reset/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  verifyEmail: (token: string) =>
    request<{ user: UserView; token: string }>("/api/v1/auth/verify-email", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    }),

  resendVerification: (email: string) =>
    request<{ ok: boolean; cooldown?: number }>("/api/v1/auth/resend-verification", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    }),

  unlinkOauth: (provider: string) =>
    request<{ user: UserView }>(`/api/v1/auth/oauth/${encodeURIComponent(provider)}`, {
      method: "DELETE",
    }),

  passkeyRegisterOptions: () =>
    request<PasskeyCreationOptions>("/api/v1/auth/passkeys/register/options", { method: "POST" }),

  passkeyRegisterVerify: (payload: PasskeyVerifyPayload) =>
    request<{ user: UserView }>("/api/v1/auth/passkeys/register/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  passkeyLoginOptions: () =>
    request<PasskeyRequestOptions>("/api/v1/auth/passkeys/login/options", { method: "POST" }),

  passkeyLoginVerify: (payload: PasskeyVerifyPayload) =>
    request<{ user: UserView; token: string }>("/api/v1/auth/passkeys/login/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deletePasskey: (credentialId: string) =>
    request<{ user: UserView }>(`/api/v1/auth/passkeys/${encodeURIComponent(credentialId)}`, {
      method: "DELETE",
    }),

  getWorkspaceSso: (tenantId: string) =>
    request<WorkspaceSsoSettings>(workspaceSsoPath(tenantId)),

  saveWorkspaceSso: (
    tenantId: string, payload: { revision: string; issuer: string; client_id: string; client_secret: string },
  ) =>
    request<WorkspaceSsoSettings>(workspaceSsoPath(tenantId), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  setWorkspaceSsoEnabled: (tenantId: string, revision: string, enabled: boolean) =>
    request<WorkspaceSsoSettings>(workspaceSsoPath(tenantId) + "/enabled", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ revision, enabled }),
    }),

  beginWorkspaceSso: (tenantId: string, purpose: "bind" | "test") =>
    request<{ authorization_url: string }>(workspaceSsoPath(tenantId) + "/" + purpose, { method: "POST" }),

  getWorkspaceBilling: (tenantId: string) =>
    request<WorkspaceBillingView>(workspaceBillingPath(tenantId)),

  startBillingCheckout: (tenantId: string, plan: string) =>
    request<{ url: string }>(workspaceBillingPath(tenantId) + "/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ plan }),
    }),

  openBillingPortal: (tenantId: string) =>
    request<{ url: string }>(workspaceBillingPath(tenantId) + "/portal", { method: "POST" }),

  previewInvite: (token: string) =>
    request<{ email: string; role: string; tenant_name: string; expires_at: string; sso_available?: boolean }>(
      `/api/v1/auth/invitations/preview?token=${encodeURIComponent(token)}`,
    ),

  createInvitation: (
    tenantId: string,
    payload: { email?: string; username?: string; role: string },
  ) =>
    request<WorkspaceInviteResult>(
      `/api/v1/tenants/${encodeURIComponent(tenantId)}/invitations`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
    ),

  getPeople: () => request<PeopleDirectory>("/api/v1/people"),

  searchPeople: (query: string) =>
    request<PublicProfile[]>(`/api/v1/people/search?q=${encodeURIComponent(query)}`),

  previewJoinLink: (token: string) =>
    request<JoinLinkPreview>(`/api/v1/auth/join-links/preview?token=${encodeURIComponent(token)}`),

  redeemJoinLink: (token: string) =>
    request<{ status: string; tenant_id: string; role: string }>("/api/v1/people/join-links/redeem", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    }),

  listJoinLinks: (tenantId: string) =>
    request<JoinLink[]>(`/api/v1/tenants/${encodeURIComponent(tenantId)}/join-links`),

  createJoinLink: (
    tenantId: string,
    payload: { role: string; expires_in_days: number; max_uses: number },
  ) =>
    request<JoinLink>(`/api/v1/tenants/${encodeURIComponent(tenantId)}/join-links`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteJoinLink: (tenantId: string, linkId: string) =>
    request<{ deleted: string }>(
      `/api/v1/tenants/${encodeURIComponent(tenantId)}/join-links/${encodeURIComponent(linkId)}`,
      { method: "DELETE" },
    ),

  acceptInvite: (inviteId: string) =>
    request<{ status: string; tenant_id: string }>(
      `/api/v1/people/invitations/${encodeURIComponent(inviteId)}/accept`,
      { method: "POST" },
    ),

  declineInvite: (inviteId: string, reason: string) =>
    request<{ status: string; tenant_id: string }>(
      `/api/v1/people/invitations/${encodeURIComponent(inviteId)}/decline`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ invite_id: inviteId, reason }),
      },
    ),

  uploadOauthIcon: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<{ icon_url: string }>("/api/v1/identity/oauth-icon", {
      method: "POST",
      body: fd,
    });
  },

  revokeInvitation: (tenantId: string, inviteId: string) =>
    request<{ deleted: string }>(
      `/api/v1/tenants/${encodeURIComponent(tenantId)}/invitations/${encodeURIComponent(inviteId)}`,
      { method: "DELETE" },
    ),

  getIdentityConfig: () => request<IdentityConfig>("/api/v1/identity/config"),

  updateIdentityConfig: (payload: IdentityConfigUpdate) =>
    request<IdentityConfig>("/api/v1/identity/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  testSmtp: (
    to: string,
    smtp?: {
      enabled?: boolean;
      host?: string;
      port?: number;
      username?: string;
      password?: string;
      clear_password?: boolean;
      from_address?: string;
      from_name?: string;
      security?: "starttls" | "ssl" | "none";
    },
  ) =>
    request<{ ok: boolean; to: string }>("/api/v1/identity/smtp/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(smtp ? { to, smtp } : { to }),
    }),

  listTenants: () => request<TenantView[]>("/api/v1/tenants"),

  createTenant: (payload: { name: string; plan?: string }) =>
    request<TenantView>("/api/v1/tenants", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updateTenant: (tenantId: string, payload: { name?: string; plan?: string }) =>
    request<TenantView>(`/api/v1/tenants/${encodeURIComponent(tenantId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteTenant: (tenantId: string) =>
    request<{ deleted: string; name: string }>(
      `/api/v1/tenants/${encodeURIComponent(tenantId)}`,
      { method: "DELETE" },
    ),

  listAdminUsers: () => request<UserView[]>("/api/v1/admin/users"),

  createAdminUser: (payload: {
    email: string;
    username: string;
    password: string;
    role: UserRole;
    tenant_ids?: string[];
    tenant_roles?: Record<string, UserRole>;
  }) =>
    request<UserView>("/api/v1/admin/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updateAdminUser: (
    userId: string,
    payload: {
      role?: UserRole;
      is_active?: boolean;
      tenant_id?: string;
      tenant_ids?: string[];
      tenant_roles?: Record<string, UserRole>;
    },
  ) =>
    request<UserView>(`/api/v1/admin/users/${encodeURIComponent(userId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  setUserAccess: (userId: string, payload: { status: "active" | "disabled" | "banned"; reason?: string }) =>
    request<{ user: UserView }>(`/api/v1/auth/moderation/users/${encodeURIComponent(userId)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  setWorkspaceAccess: (
    tenantId: string,
    payload: { status: "active" | "disabled" | "banned"; reason?: string },
  ) =>
    request<{ tenant: TenantView }>(`/api/v1/auth/moderation/workspaces/${encodeURIComponent(tenantId)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  setAppealContact: (userId: string | null) =>
    request<{ appeal_contact_user_id: string; platform_contact_email: string | null }>(
      "/api/v1/auth/moderation/appeal-contact",
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId }),
      },
    ),

  deleteAdminUser: (userId: string) =>
    request<{ deleted: string; username: string }>(
      `/api/v1/admin/users/${encodeURIComponent(userId)}`,
      { method: "DELETE" },
    ),

  updateAdminPolicy: (payload: {
    allow_open_signup?: boolean;
    default_signup_role?: string;
    min_password_length?: number;
    session_ttl_hours?: number;
    allowed_email_domains?: string[];
    allow_workspace_creation?: boolean;
  }) =>
    request<{
      allow_open_signup: boolean;
      default_signup_role: string;
      min_password_length: number;
      session_ttl_hours: number;
      allowed_email_domains: string[];
      allow_workspace_creation: boolean;
    }>("/api/v1/admin/policy", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listConversations: () => request<ChatConversation[]>("/api/v1/chat/conversations"),

  createConversation: (payload: {
    collection_name: string;
    title?: string;
    model?: string;
  }) =>
    request<ChatConversation>("/api/v1/chat/conversations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updateConversation: (
    conversationId: string,
    payload: { title?: string; model?: string; collection_name?: string },
  ) =>
    request<ChatConversation>(`/api/v1/chat/conversations/${encodeURIComponent(conversationId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteConversation: (conversationId: string) =>
    request<{ deleted: string }>(
      `/api/v1/chat/conversations/${encodeURIComponent(conversationId)}`,
      { method: "DELETE" },
    ),

  loginOrRegister: (payload: {
    email: string;
    password: string;
    remember_me?: boolean;
    username?: string;
    tenant_name?: string;
    invite_token?: string;
    join_token?: string;
    accept_terms?: boolean;
    terms_version?: string;
  }) =>
    request<{ user: UserView; token: string; created: boolean; verification_required?: boolean }>(
      "/api/v1/auth/login-or-register",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
    ),

  // Usage
  getUsageSummary: (
    days = 30,
    scope: "workspace" | "me" = "workspace",
    refreshPricing = false,
  ) =>
    request<UsageSummary>(
      `/api/v1/usage/summary?days=${days}&scope=${scope}${refreshPricing ? "&refresh_pricing=true" : ""}`,
    ),

  analyzeExampleText: (workspaceId: string, text: string) =>
    request<{ characters: number; lines: number }>(
      `/api/v1/workspaces/${encodeURIComponent(workspaceId)}/agent-example/text-stats`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      },
    ),

  // API keys
  listApiKeyScopes: (workspaceId: string) => request<ApiKeyScope[]>(workspaceApiKeysPath(workspaceId) + "/scopes"),
  listApiKeys: (workspaceId: string) => request<ApiKeyView[]>(workspaceApiKeysPath(workspaceId)),
  createApiKey: (workspaceId: string, name: string, scopes: string[]) =>
    request<{ key: ApiKeyView; plaintext: string }>(workspaceApiKeysPath(workspaceId), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, scopes }),
    }),
  revokeApiKey: (workspaceId: string, keyId: string) =>
    request<{ revoked: boolean }>(`${workspaceApiKeysPath(workspaceId)}/${encodeURIComponent(keyId)}`, {
      method: "DELETE",
    }),

  // Benchmarks
};
