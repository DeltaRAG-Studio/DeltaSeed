import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { copyToClipboard } from "@/lib/utils";
import { buildApiUsagePrompt } from "./apiUsagePrompt";

function shellQuote(value: string) {
  return "'" + value.replaceAll("'", "'\"'\"'") + "'";
}

interface Endpoint {
  method: string;
  path: string;
  scope: string;
  body?: unknown;
  /** The route only exists when the optional AI module is mounted. */
  optional?: boolean;
}

/**
 * Copy-ready curl examples for the endpoints a workspace API key can actually call.
 * Extend `ENDPOINTS` when the product adds a programmatic route — the card, the curl
 * builder and the "copy as AI prompt" export all read from the same list.
 */
const ENDPOINTS: Endpoint[] = [
  { method: "GET", path: "/api/v1/usage/summary?days=30", scope: "usage:read" },
  { method: "GET", path: "/api/v1/chat/models", scope: "chat:use", optional: true },
  { method: "GET", path: "/api/v1/chat/conversations", scope: "chat:use", optional: true },
  {
    method: "POST",
    path: "/api/v1/chat/conversations",
    scope: "chat:use",
    body: { title: "Release notes" },
    optional: true,
  },
  {
    method: "GET",
    path: "/api/v1/chat/conversations/{conversation_id}",
    scope: "chat:use",
    optional: true,
  },
  {
    method: "DELETE",
    path: "/api/v1/chat/conversations/{conversation_id}",
    scope: "chat:use",
    optional: true,
  },
  {
    method: "POST",
    path: "/api/v1/chat/completions",
    scope: "chat:use",
    body: { messages: [{ role: "user", content: "Summarise our onboarding checklist." }], stream: false },
    optional: true,
  },
];

export function ApiToolExamples() {
  const { t, locale } = useI18n();
  const [copied, setCopied] = useState("");
  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(""), 1600);
    return () => window.clearTimeout(timer);
  }, [copied]);

  const origin = window.location.origin;
  const examples = ENDPOINTS.map((endpoint) => {
    const lines = [
      `curl -fsS -X ${endpoint.method} ${shellQuote(origin + endpoint.path)}`,
      '-H "Authorization: Bearer $STACKSPROUT_API_KEY"',
    ];
    if (endpoint.body) {
      lines.push("-H 'Content-Type: application/json'", `-d ${shellQuote(JSON.stringify(endpoint.body))}`);
    }
    return { ...endpoint, curl: lines.join(" \\\n  ") };
  });
  const copy = async (value: string, id: string) => {
    if (await copyToClipboard(value)) setCopied(id);
    else toast.error(t("api.copyFailed"));
  };

  const optionalLabel = localize(locale, "需挂载 AI 模块", "needs the AI module");

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-fg">{t("api.endpointsTitle")}</h3>
          <p className="mt-1 text-xs leading-relaxed text-fg-muted">{t("api.endpointsHint")}</p>
        </div>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => void copy(buildApiUsagePrompt(locale, origin, examples), "ai-prompt")}
        >
          {copied === "ai-prompt" ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          <span aria-live="polite">{copied === "ai-prompt" ? t("api.copied") : t("api.copyAiPrompt")}</span>
        </Button>
      </div>
      <div className="mt-3 space-y-2">
        {examples.map((endpoint) => {
          const id = `${endpoint.method} ${endpoint.path}`;
          return (
            <div key={id} className="rounded-xl border border-hairline">
              <div className="flex flex-wrap items-center gap-2 px-3 py-2">
                <Badge className="text-[10px]">{endpoint.method}</Badge>
                <code className="min-w-0 break-all text-[11.5px] text-fg">{endpoint.path}</code>
                {endpoint.optional && (
                  <Badge className="text-[10px] text-fg-muted">{optionalLabel}</Badge>
                )}
                <Badge className="ml-auto text-[10px] text-fg-muted">{endpoint.scope || t("api.anyKey")}</Badge>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void copy(endpoint.curl, id)}
                >
                  {copied === id ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied === id ? t("api.copied") : t("api.copyCurl")}
                </Button>
              </div>
              <pre className="overflow-x-auto border-t border-hairline bg-muted/40 px-3 py-2 font-mono text-[10.5px] leading-relaxed text-fg-secondary">
                {endpoint.curl}
              </pre>
            </div>
          );
        })}
      </div>
      <a className="mt-3 inline-block text-xs text-fg-muted underline" href="/openapi.json" target="_blank" rel="noreferrer">
        {t("api.interopHint")}
      </a>
    </Card>
  );
}
