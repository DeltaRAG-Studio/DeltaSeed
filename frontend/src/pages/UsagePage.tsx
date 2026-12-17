import { useQuery } from "@tanstack/react-query";
import { Activity, Coins, Gauge } from "lucide-react";
import { useMemo, useState } from "react";
import { api } from "@/api/client";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { dailyUsageCsv } from "@/lib/usageCsv";
import { useAuthStore } from "@/stores/authStore";

type Row = { label: string; prompt: number; output: number; total: number; events: number };

type Loose = Record<string, unknown>;

function castRows(rows: readonly unknown[]): Loose[] {
  return rows as unknown as Loose[];
}

function sumRows(rows: readonly unknown[], key: string): Row[] {
  return castRows(rows).map((row) => ({
    label: String(row[key] ?? "-"),
    prompt: Number(row.prompt_tokens ?? 0),
    output: Number(row.output_tokens ?? 0),
    total: Number(row.total_tokens ?? 0),
    events: Number(row.events ?? 0),
  }));
}

function formatTokens(value: number): string {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  return String(value);
}

function Breakdown({ title, rows }: { title: string; rows: Row[] }) {
  const { locale } = useI18n();
  const [expanded, setExpanded] = useState(false);
  const max = Math.max(1, ...rows.map((r) => r.total));
  return (
    <Card className="p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-fg-muted">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-xs text-fg-muted">—</p>
      ) : (
        <ul className="space-y-2">
          {(expanded ? rows : rows.slice(0, 8)).map((row) => (
            <li key={row.label} className="space-y-1">
              <div className="flex items-baseline justify-between gap-3 text-xs">
                <span className="truncate text-fg-secondary">{row.label}</span>
                <span className="shrink-0 font-medium tabular-nums text-fg">
                  {formatTokens(row.total)}
                </span>
              </div>
              <div className="h-1 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-accent"
                  style={{ width: `${Math.max(2, (row.total / max) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
      {rows.length > 8 && (
        <Button variant="ghost" size="sm" className="mt-3" aria-expanded={expanded}
          onClick={() => setExpanded(!expanded)}>
          {expanded ? localize(locale, "收起", "Show less")
            : localize(locale, `查看全部 ${rows.length} 项`, `Show all ${rows.length}`)}
        </Button>
      )}
    </Card>
  );
}

export function UsagePage() {
  const { t, locale } = useI18n();
  const { activeTenant, currentUser } = useAuthStore();
  const [days, setDays] = useState(30);

  const isAdmin = (currentUser?.effective_role || currentUser?.role) === "admin";
  const [selectedScope, setScope] = useState<"workspace" | "me">(isAdmin ? "workspace" : "me");

  const scope = isAdmin ? selectedScope : "me";
  const { data, isLoading, isError, isFetching, refetch } = useQuery({
    queryKey: ["usage", activeTenant?.tenant_id, currentUser?.user_id, days, scope],
    queryFn: () => api.getUsageSummary(days, scope),
  });

  const byDay = useMemo(
    () =>
      castRows(data?.by_day ?? []).map((row) => ({
        label: String(row.day ?? ""),
        prompt: Number(row.prompt_tokens ?? 0),
        output: Number(row.output_tokens ?? 0),
        total: Number(row.total_tokens ?? 0),
        events: Number(row.events ?? 0),
      })),
    [data],
  );

  const totals = data?.totals;
  const total = Number(totals?.total_tokens ?? 0);
  const prompt = Number(totals?.prompt_tokens ?? 0);
  const output = Number(totals?.output_tokens ?? 0);
  const events = Number(totals?.events ?? 0);

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-fg">{t("nav.usage")}</h1>
          <p className="mt-0.5 text-xs text-fg-muted">
            {localize(locale, "按来源、模型与成员统计的 token 用量", "Token usage by source, model and member")}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {data?.by_day?.length && !isError && !isFetching ? (
            <a
              className="rounded-lg border border-hairline-strong px-2 py-1 text-xs text-fg-secondary hover:text-fg"
              download={`usage-${data.scope}-${data.days}d.csv`}
              href={`data:text/csv;charset=utf-8,${encodeURIComponent(dailyUsageCsv(data.by_day))}`}
            >
              {localize(locale, "导出每日用量 CSV", "Export daily CSV")}
            </a>
          ) : null}
          {isAdmin && (
            <div className="flex rounded-lg border border-hairline-strong p-0.5">
              {(["workspace", "me"] as const).map((option) => (
                <button
                  key={option}
                  type="button"
                  aria-pressed={scope === option}
                  onClick={() => setScope(option)}
                  className={`rounded-md px-2 py-1 text-[11px] ${
                    scope === option ? "bg-accent/10 text-accent" : "text-fg-muted hover:text-fg"
                  }`}
                >
                  {option === "workspace"
                    ? localize(locale, "工作区", "Workspace")
                    : localize(locale, "仅我", "Only me")}
                </button>
              ))}
            </div>
          )}
          <div className="flex rounded-lg border border-hairline-strong p-0.5">
            {[7, 30, 90].map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={days === option}
                onClick={() => setDays(option)}
                className={`rounded-md px-2 py-1 text-[11px] ${
                  days === option ? "bg-accent/10 text-accent" : "text-fg-muted hover:text-fg"
                }`}
              >
                {option}d
              </button>
            ))}
          </div>
        </div>
      </div>

      {data && <div className="grid gap-3 sm:grid-cols-3">
        {[
          { icon: Coins, label: localize(locale, "总 token", "Total tokens"), value: formatTokens(total) },
          { icon: Gauge, label: localize(locale, "输入 / 输出", "Input / output"), value: `${formatTokens(prompt)} / ${formatTokens(output)}` },
          { icon: Activity, label: localize(locale, "事件数", "Events"), value: String(events) },
        ].map((card) => (
          <Card key={card.label} className="p-4">
            <div className="flex items-center gap-2 text-[11px] text-fg-muted">
              <card.icon className="h-3.5 w-3.5" />
              {card.label}
            </div>
            <p className="mt-2 text-xl font-semibold tabular-nums text-fg">{card.value}</p>
          </Card>
        ))}
      </div>}

      {isError && (
        <Card className="p-4 text-sm">
          <p role="alert">{data
            ? localize(locale, "刷新失败，当前显示上次的统计。", "Refresh failed. Showing previous results.")
            : localize(locale, "用量加载失败，请点击刷新重试。", "Could not load usage. Select Refresh to retry.")}</p>
        </Card>
      )}
      {isLoading ? (
        <Card className="p-6 text-xs text-fg-muted">…</Card>
      ) : !data ? null : events === 0 ? (
        <Card className="space-y-2 p-6">
          <p className="text-sm font-medium text-fg">
            {localize(locale, "还没有用量记录", "No usage recorded yet")}
          </p>
          <p className="text-xs text-fg-muted">
            {localize(
              locale,
              "接入 AI 模块或自己的计量接口后，这里会自动出现按来源、模型和成员的统计。",
              "Once the AI module (or your own metered endpoints) start writing usage events, breakdowns appear here automatically.",
            )}
          </p>
        </Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Breakdown title={localize(locale, "按来源", "By source")} rows={sumRows(data?.by_source ?? [], "source")} />
          <Breakdown title={localize(locale, "按模型", "By model")} rows={sumRows(data?.by_model ?? [], "model")} />
          <Breakdown title={localize(locale, "按成员", "By member")} rows={sumRows(data?.by_user ?? [], "user_id")} />
          <Breakdown title={localize(locale, "按天", "By day")} rows={byDay} />
        </div>
      )}

      <div className="flex items-center gap-2 text-[11px] text-fg-muted">
        <Badge>{t("nav.usage")}</Badge>
        <span>
          {localize(
            locale,
            "模板只统计 token，不内置第三方定价与汇率。",
            "This template reports tokens only; external pricing and FX are intentionally not bundled.",
          )}
        </span>
        <Button variant="ghost" size="sm" className="ml-auto h-6 px-2 text-[11px]" disabled={isFetching} onClick={() => void refetch()}>
          {localize(locale, "刷新", "Refresh")}
        </Button>
      </div>
    </div>
  );
}
