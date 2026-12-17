import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Building2, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { Button, Card, Input } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";

/**
 * Workspace SSO entry point.
 *
 * IdP redirects are full-page navigations, so this page only needs to turn "which
 * workspace?" into the start URL. The workspace part is accepted as a slug or an id;
 * the server decides whether SSO is actually enabled, and an unknown workspace
 * redirects back to the sign-in page with a message rather than leaking existence.
 */
export function SsoPage() {
  const { locale } = useI18n();
  const [workspace, setWorkspace] = useState("");

  const { data: health } = useQuery({
    queryKey: ["system-health"],
    queryFn: () => api.getHealth(),
    staleTime: 60_000,
    retry: false,
  });

  const available = Boolean(health?.features?.includes("sso"));
  const target = workspace.trim();

  function start() {
    if (!target) return;
    window.location.assign(`/api/v1/auth/sso/${encodeURIComponent(target)}/start`);
  }

  return (
    <div className="flex min-h-dvh items-center justify-center bg-canvas px-4 py-12 text-fg">
      <div className="w-full max-w-md space-y-4">
        <Card className="space-y-4 p-6">
          <div className="flex items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-accent/15 text-accent">
              <ShieldCheck className="h-4.5 w-4.5" />
            </span>
            <div>
              <h1 className="text-sm font-semibold text-fg">
                {localize(locale, "企业单点登录", "Enterprise single sign-on")}
              </h1>
              <p className="text-[11px] text-fg-muted">
                {localize(
                  locale,
                  "使用你所在工作区的身份提供方登录。",
                  "Sign in through your workspace identity provider.",
                )}
              </p>
            </div>
          </div>

          {health && !available && (
            <p className="rounded-lg border border-hairline bg-sidebar/50 px-3 py-2 text-[11px] leading-relaxed text-fg-muted">
              {localize(
                locale,
                "此部署未启用企业 SSO。请用邮箱和密码登录，或联系管理员。",
                "This deployment has not enabled enterprise SSO. Use email and password, or ask your administrator.",
              )}
            </p>
          )}

          <form
            className="space-y-2"
            onSubmit={(event) => {
              event.preventDefault();
              start();
            }}
          >
            <label className="space-y-1">
              <span className="text-[11px] text-fg-muted">
                {localize(locale, "工作区标识", "Workspace")}
              </span>
              <div className="flex items-center gap-2 rounded-lg border border-hairline-strong bg-elevated px-2.5">
                <Building2 className="h-3.5 w-3.5 shrink-0 text-fg-muted" />
                <Input
                  value={workspace}
                  onChange={(event) => setWorkspace(event.target.value)}
                  placeholder={localize(locale, "例如 acme", "e.g. acme")}
                  className="border-0 bg-transparent px-0 focus-visible:ring-0"
                  autoFocus
                  spellCheck={false}
                />
              </div>
            </label>
            <p className="text-[11px] text-fg-muted">
              {localize(
                locale,
                "标识通常是工作区地址里的短名，可以向管理员索取登录链接。",
                "This is usually the short name in the workspace URL; your administrator can also give you the sign-in link.",
              )}
            </p>
            <Button type="submit" className="w-full" disabled={!target}>
              {localize(locale, "继续", "Continue")}
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </form>

          <div className="text-center text-[11px] text-fg-muted">
            <Link to="/login" className="text-accent hover:underline">
              {localize(locale, "返回邮箱登录", "Back to email sign-in")}
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
