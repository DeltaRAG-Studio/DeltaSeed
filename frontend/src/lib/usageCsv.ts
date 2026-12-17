import type { UsageByDay } from "@/api/types";

export function dailyUsageCsv(rows: readonly UsageByDay[]): string {
  const lines = ["day,prompt_tokens,output_tokens,total_tokens,events"];
  for (const row of rows) {
    const day = /^\d{4}-\d{2}-\d{2}$/.test(row.day) ? row.day : "unknown";
    const counts = [row.prompt_tokens, row.output_tokens, row.total_tokens, row.events];
    lines.push([day, ...counts.map((n) => Number.isFinite(n) ? n : "")].join(","));
  }
  return lines.join("\r\n") + "\r\n";
}
