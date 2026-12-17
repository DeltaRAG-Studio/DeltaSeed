import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Copy, ExternalLink, KeyRound, Link2, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/api/client";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { useAuthStore } from "@/stores/authStore";

/**
 * Enterprise SSO settings.
 *
 * The backend enforces the order — save, then test, then enable — so this form mirrors
 * it rather than hiding the controls: an administrator who wonders why "Enable" is
 * disabled sees the test step right above it.
 */
export function WorkspaceSsoCard() {
  const { t, locale } = useI18n();
  const qc = useQueryClient();
  const { activeTenant, refresh } = useAuthStore();
  const tenantId = activeTenant?.tenant_id ?? "";
  const workspaceName = activeTenant?.name ?? "Workspace";

  const { data, isLoading } = useQuery({
    queryKey: ["workspace-sso", tenantId],
    queryFn: () => api.getWorkspaceSso(tenantId),
    enabled: Boolean(tenantId),
    // A 404 means the deployment did not enable the feature at all.
    retry: false,
  });

  const [issuer, setIssuer] = useState("");
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  const [justLinked, setJustLinked] = useState(false);

  useEffect(() => {
    if (data) {
      setIssuer(data.issuer);
      setClientId(data.client_id);
      setSecret("");
    }
  }, [data]);

  // The OIDC callback lands back on /settings with a marker.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("sso_tested") === "1") {
      toast.success(t("sso.tested"));
      void qc.invalidateQueries({ queryKey: ["workspace-sso", tenantId] });
      window.history.replaceState({}, "", "/settings");
    }
    if (params.get("linked") === "enterprise-sso") {
      setJustLinked(true);
      toast.success(t("sso.linked"));
      void qc.invalidateQueries({ queryKey: ["workspace-sso", tenantId] });
      window.history.replaceState({}, "", "/settings");
    }
  }, [qc, t, tenantId]);

  const onError = (err: unknown) =>
    toast.error(err instanceof ApiError ? err.message : String(err));

  const save = useMutation({
    mutationFn: () =>
      api.saveWorkspaceSso(tenantId, {
        revision: data?.revision ?? "",
        issuer: issuer.trim(),
        client_id: clientId.trim(),
        client_secret: secret,
      }),
    onSuccess: async (next) => {
      setSecret("");
      qc.setQueryData(["workspace-sso", tenantId], next);
      toast.success(t("sso.saved"));
    },
    onError,
  });

  const toggle = useMutation({
    mutationFn: (enabled: boolean) =>
      api.setWorkspaceSsoEnabled(tenantId, data?.revision ?? "", enabled),
    onSuccess: async (next) => {
      qc.setQueryData(["workspace-sso", tenantId], next);
      await refresh();
    },
    onError,
  });

  const launch = useMutation({
    mutationFn: (purpose: "test" | "bind") => api.beginWorkspaceSso(tenantId, purpose),
    onSuccess: (res) => window.location.assign(res.authorization_url),
    onError,
  });

  // The route is mounted only when the deployment enables the feature.
  if (!data && (isLoading || !tenantId)) return null;
  if (!data) return null;

  const canManage = data.can_manage;
  const missingOrigin = canManage && !data.callback_url;

  return (
    <Card className="space-y-3 p-5">
      <div className="flex flex-wrap items-center gap-2">
        <ShieldCheck className="h-4 w-4 text-fg-muted" />
        <h2 className="text-sm font-semibold text-fg">{t("sso.title", { workspace: workspaceName })}</h2>
        {data.enabled && <Badge>{localize(locale, "已启用", "Enabled")}</Badge>}
        {data.tested_at && (
          <Badge>
            <CheckCircle2 className="mr-1 h-3 w-3" />
            {t("sso.tested")}
          </Badge>
        )}
        {data.linked && (
          <Badge>
            <Link2 className="mr-1 h-3 w-3" />
            {localize(locale, "已绑定", "Linked")}
          </Badge>
        )}
      </div>

      <p className="text-[11px] leading-relaxed text-fg-muted">{t("sso.optional")}</p>

      {missingOrigin && (
        <p className="rounded-lg border border-hairline bg-sidebar/50 px-3 py-2 text-[11px] text-fg-muted">
          {t("sso.needOrigin")}
        </p>
      )}

      {canManage && (
        <>
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="space-y-1">
              <span className="text-[11px] text-fg-muted">Issuer URL</span>
              <Input
                value={issuer}
                onChange={(event) => setIssuer(event.target.value)}
                placeholder="https://idp.example.com"
                spellCheck={false}
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] text-fg-muted">Client ID</span>
              <Input
                value={clientId}
                onChange={(event) => setClientId(event.target.value)}
                spellCheck={false}
              />
            </label>
            <label className="space-y-1 sm:col-span-2">
              <span className="text-[11px] text-fg-muted">Client secret</span>
              <Input
                type="password"
                value={secret}
                onChange={(event) => setSecret(event.target.value)}
                placeholder={data.has_secret ? t("sso.keepSecret") : ""}
                autoComplete="off"
              />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              disabled={!issuer.trim() || !clientId.trim() || save.isPending || missingOrigin}
              onClick={() => save.mutate()}
            >
              <KeyRound className="h-3.5 w-3.5" />
              {t("sso.saveDraft")}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={!data.has_secret || launch.isPending || missingOrigin}
              onClick={() => launch.mutate("test")}
            >
              {t("sso.test")}
            </Button>
            <Button
              size="sm"
              disabled={!data.tested_at || toggle.isPending || missingOrigin}
              onClick={() => toggle.mutate(!data.enabled)}
            >
              {data.enabled ? t("sso.disable") : t("sso.enable")}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={!data.enabled || launch.isPending || justLinked}
              onClick={() => launch.mutate("bind")}
            >
              <Link2 className="h-3.5 w-3.5" />
              {t("sso.bind")}
            </Button>
          </div>
        </>
      )}

      {canManage && data.callback_url && (
        <div className="space-y-1">
          <span className="text-[11px] text-fg-muted">{t("sso.callback")}</span>
          <div className="flex items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded-md border border-hairline bg-muted/40 px-2 py-1 font-mono text-[11px] text-fg-secondary">
              {data.callback_url}
            </code>
            <Button
              size="sm"
              variant="ghost"
              className="h-7 px-2"
              onClick={() => {
                void navigator.clipboard.writeText(data.callback_url);
                toast.success(localize(locale, "已复制", "Copied"));
              }}
            >
              <Copy className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      )}

      {data.enabled && (
        <div className="space-y-1">
          <span className="text-[11px] text-fg-muted">{t("sso.loginLink")}</span>
          <div className="flex items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded-md border border-hairline bg-muted/40 px-2 py-1 font-mono text-[11px] text-fg-secondary">
              {data.login_url || `${window.location.origin}/api/v1/auth/sso/${tenantId}/start`}
            </code>
            <a
              className="inline-flex h-7 items-center gap-1 rounded-lg px-2 text-[11px] text-accent hover:underline"
              href={data.login_url || `/api/v1/auth/sso/${tenantId}/start`}
            >
              <ExternalLink className="h-3.5 w-3.5" />
              {localize(locale, "打开", "Open")}
            </a>
          </div>
        </div>
      )}

      <p className="text-[11px] leading-relaxed text-fg-muted">{t("sso.sessionScope")}</p>
    </Card>
  );
}
