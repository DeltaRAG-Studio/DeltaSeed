import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound, ShieldCheck, Trash2, UserCog } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/api/client";
import { Badge, Button, Card, Dialog, DialogContent, DialogHeader, DialogTitle, Input } from "@/components/ui/primitives";
import { WorkspaceBillingCard } from "@/components/settings/WorkspaceBillingCard";
import { WorkspaceSsoCard } from "@/components/settings/WorkspaceSsoCard";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { useAuthStore } from "@/stores/authStore";

export function SettingsPage() {
  const { t, locale } = useI18n();
  const qc = useQueryClient();
  const { currentUser, activeTenant, refresh } = useAuthStore();
  const isWorkspaceAdmin = currentUser?.role === "admin";
  const tenantId = activeTenant?.tenant_id ?? "default";

  // --- workspace name ---
  const [workspaceName, setWorkspaceName] = useState(activeTenant?.name ?? "");
  const renameMutation = useMutation({
    mutationFn: () => api.updateTenant(tenantId, { name: workspaceName.trim() }),
    onSuccess: async () => {
      await refresh();
      toast.success(localize(locale, "工作区已更新", "Workspace updated"));
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : String(err)),
  });

  // --- api keys ---
  const keysQuery = useQuery({
    queryKey: ["api-keys", tenantId],
    queryFn: () => api.listApiKeys(tenantId),
  });
  const scopesQuery = useQuery({
    queryKey: ["api-key-scopes", tenantId],
    queryFn: () => api.listApiKeyScopes(tenantId),
  });

  const [createOpen, setCreateOpen] = useState(false);
  const [keyName, setKeyName] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<string[]>([]);
  const [plaintext, setPlaintext] = useState("");

  const createMutation = useMutation({
    mutationFn: () => api.createApiKey(tenantId, keyName.trim(), selectedScopes),
    onSuccess: async (res) => {
      setPlaintext(res.plaintext);
      setKeyName("");
      setSelectedScopes([]);
      await qc.invalidateQueries({ queryKey: ["api-keys", tenantId] });
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : String(err)),
  });

  const revokeMutation = useMutation({
    mutationFn: (keyId: string) => api.revokeApiKey(tenantId, keyId),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["api-keys", tenantId] });
      toast.success(localize(locale, "密钥已撤销", "Key revoked"));
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : String(err)),
  });

  // --- platform policy (admin only) ---
  const policyQuery = useQuery({
    queryKey: ["platform-policy"],
    queryFn: () => api.getPolicy(),
    enabled: isWorkspaceAdmin,
  });
  const policyMutation = useMutation({
    mutationFn: (payload: Parameters<typeof api.updatePolicy>[0]) => api.updatePolicy(payload),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["platform-policy"] });
      toast.success(localize(locale, "策略已保存", "Policy saved"));
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : String(err)),
  });

  const policy = policyQuery.data;

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-fg">{t("nav.settings")}</h1>
        <p className="mt-0.5 text-xs text-fg-muted">{t("nav.settingsShort")}</p>
      </div>

      {/* Account */}
      <Card className="space-y-3 p-5">
        <div className="flex items-center gap-2">
          <UserCog className="h-4 w-4 text-fg-muted" />
          <h2 className="text-sm font-semibold text-fg">
            {localize(locale, "账号", "Account")}
          </h2>
        </div>
        <dl className="grid gap-2 text-xs sm:grid-cols-2">
          <div className="flex justify-between gap-3 border-b border-hairline py-1.5">
            <dt className="text-fg-muted">{localize(locale, "用户名", "Username")}</dt>
            <dd className="text-fg-secondary">{currentUser?.username}</dd>
          </div>
          <div className="flex justify-between gap-3 border-b border-hairline py-1.5">
            <dt className="text-fg-muted">{localize(locale, "邮箱", "Email")}</dt>
            <dd className="truncate text-fg-secondary">{currentUser?.email}</dd>
          </div>
          <div className="flex justify-between gap-3 border-b border-hairline py-1.5">
            <dt className="text-fg-muted">{localize(locale, "平台角色", "Platform role")}</dt>
            <dd className="text-fg-secondary">{currentUser?.role}</dd>
          </div>
          <div className="flex justify-between gap-3 border-b border-hairline py-1.5">
            <dt className="text-fg-muted">{localize(locale, "工作区角色", "Workspace role")}</dt>
            <dd className="text-fg-secondary">{currentUser?.effective_role ?? currentUser?.role}</dd>
          </div>
        </dl>
      </Card>

      {/* Workspace */}
      <Card className="space-y-3 p-5">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-fg-muted" />
          <h2 className="text-sm font-semibold text-fg">
            {localize(locale, "工作区", "Workspace")}
          </h2>
          <Badge>{activeTenant?.plan ?? "personal"}</Badge>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex-1 space-y-1">
            <span className="text-[11px] text-fg-muted">{localize(locale, "名称", "Name")}</span>
            <Input
              value={workspaceName}
              onChange={(event) => setWorkspaceName(event.target.value)}
              disabled={!isWorkspaceAdmin}
              placeholder={activeTenant?.name}
            />
          </label>
          <Button
            size="sm"
            disabled={!isWorkspaceAdmin || !workspaceName.trim() || renameMutation.isPending}
            onClick={() => renameMutation.mutate()}
          >
            {localize(locale, "保存", "Save")}
          </Button>
        </div>
        {!isWorkspaceAdmin && (
          <p className="text-[11px] text-fg-muted">
            {localize(locale, "仅工作区管理员可以修改名称。", "Only workspace administrators can rename it.")}
          </p>
        )}
      </Card>

      {/* Enterprise SSO (renders nothing when the deployment did not mount the module) */}
      <WorkspaceSsoCard />

      {/* Billing (renders nothing when the deployment did not mount the module) */}
      <WorkspaceBillingCard />

      {/* API keys */}
      <Card className="space-y-3 p-5">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-fg-muted" />
          <h2 className="text-sm font-semibold text-fg">
            {localize(locale, "API 密钥", "API keys")}
          </h2>
          <Button size="sm" variant="secondary" className="ml-auto" onClick={() => setCreateOpen(true)}>
            {localize(locale, "新建", "New key")}
          </Button>
        </div>

        {(keysQuery.data ?? []).length === 0 ? (
          <p className="text-xs text-fg-muted">
            {localize(locale, "还没有密钥。", "No keys yet.")}
          </p>
        ) : (
          <ul className="divide-y divide-hairline">
            {(keysQuery.data ?? []).map((key) => (
              <li key={key.key_id} className="flex flex-wrap items-center gap-2 py-2 text-xs">
                <span className="font-medium text-fg">{key.name}</span>
                <span className="font-mono text-[11px] text-fg-muted">{key.prefix}…</span>
                <span className="flex flex-wrap gap-1">
                  {key.scopes.map((scope) => (
                    <Badge key={scope}>{scope}</Badge>
                  ))}
                </span>
                <span className="ml-auto text-[11px] text-fg-muted">
                  {key.last_used_at
                    ? `${localize(locale, "上次使用", "last used")} ${String(key.last_used_at).slice(0, 10)}`
                    : localize(locale, "从未使用", "never used")}
                </span>
                {key.revoked ? (
                  <Badge>{localize(locale, "已撤销", "revoked")}</Badge>
                ) : (
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-7 px-2"
                    onClick={() => revokeMutation.mutate(key.key_id)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {/* Platform policy */}
      {isWorkspaceAdmin && (
        <Card className="space-y-3 p-5">
          <h2 className="text-sm font-semibold text-fg">
            {localize(locale, "注册与工作区策略", "Signup & workspace policy")}
          </h2>
          {policy ? (
            <div className="space-y-2 text-xs">
              {[
                {
                  key: "allow_open_signup" as const,
                  label: localize(locale, "允许开放注册", "Allow open signup"),
                  value: policy.allow_open_signup,
                },
                {
                  key: "allow_workspace_creation" as const,
                  label: localize(locale, "允许成员创建工作区", "Members may create workspaces"),
                  value: policy.allow_workspace_creation,
                },
              ].map((row) => (
                <label key={row.key} className="flex items-center justify-between gap-3 border-b border-hairline py-1.5">
                  <span className="text-fg-secondary">{row.label}</span>
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[var(--accent)]"
                    checked={row.value}
                    onChange={(event) => policyMutation.mutate({ [row.key]: event.target.checked })}
                  />
                </label>
              ))}
              <div className="flex items-center justify-between gap-3 border-b border-hairline py-1.5">
                <span className="text-fg-secondary">
                  {localize(locale, "会话有效期（小时）", "Session TTL (hours)")}
                </span>
                <Input
                  type="number"
                  min={1}
                  max={720}
                  defaultValue={policy.session_ttl_hours}
                  className="h-7 w-20 text-xs"
                  onBlur={(event) => {
                    const value = Number(event.target.value);
                    if (value && value !== policy.session_ttl_hours) {
                      policyMutation.mutate({ session_ttl_hours: value });
                    }
                  }}
                />
              </div>
              <div className="flex items-center justify-between gap-3 border-b border-hairline py-1.5">
                <span className="text-fg-secondary">
                  {localize(locale, "默认注册角色", "Default signup role")}
                </span>
                <select
                  className="h-7 rounded-md border border-hairline-strong bg-elevated px-2 text-xs text-fg"
                  value={policy.default_signup_role}
                  onChange={(event) =>
                    policyMutation.mutate({
                      default_signup_role: event.target.value as "member" | "viewer" | "pending",
                    })
                  }
                >
                  <option value="member">member</option>
                  <option value="viewer">viewer</option>
                  <option value="pending">pending</option>
                </select>
              </div>
            </div>
          ) : (
            <p className="text-xs text-fg-muted">…</p>
          )}
        </Card>
      )}

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{localize(locale, "新建 API 密钥", "New API key")}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <Input
              placeholder={localize(locale, "用途说明，例如 ci-deploy", "Label, e.g. ci-deploy")}
              value={keyName}
              onChange={(event) => setKeyName(event.target.value)}
            />
            <div className="space-y-1.5">
              {(scopesQuery.data ?? []).map((scope) => (
                <label key={scope.scope} className="flex items-start gap-2 text-xs text-fg-secondary">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-3.5 w-3.5 accent-[var(--accent)]"
                    checked={selectedScopes.includes(scope.scope)}
                    onChange={(event) =>
                      setSelectedScopes((prev) =>
                        event.target.checked
                          ? [...prev, scope.scope]
                          : prev.filter((item) => item !== scope.scope),
                      )
                    }
                  />
                  <span>
                    <span className="font-mono text-[11px] text-fg">{scope.scope}</span>
                    <span className="ml-1 text-fg-muted">{scope.description}</span>
                  </span>
                </label>
              ))}
            </div>
            {plaintext && (
              <div className="space-y-1 rounded-lg border border-hairline-strong bg-muted/50 p-2">
                <p className="text-[11px] text-fg-muted">
                  {localize(locale, "仅显示一次，请立即保存。", "Shown once — store it now.")}
                </p>
                <div className="flex items-center gap-2">
                  <code className="min-w-0 flex-1 truncate font-mono text-[11px] text-fg">{plaintext}</code>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-7 px-2"
                    onClick={() => void navigator.clipboard.writeText(plaintext)}
                  >
                    <Copy className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            )}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setCreateOpen(false)}>
                {localize(locale, "关闭", "Close")}
              </Button>
              <Button
                size="sm"
                disabled={!keyName.trim() || selectedScopes.length === 0 || createMutation.isPending}
                onClick={() => createMutation.mutate()}
              >
                {localize(locale, "创建", "Create")}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
