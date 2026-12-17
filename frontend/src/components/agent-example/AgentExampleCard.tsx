import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { Button, Card, Textarea } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";

export function AgentExampleCard({ workspaceId }: { workspaceId: string }) {
  const { locale } = useI18n();
  const inputId = useId();
  const [text, setText] = useState("");
  const queryClient = useQueryClient();
  const run = useMutation({
    mutationFn: (source: string) => api.analyzeExampleText(workspaceId, source),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["usage", workspaceId] });
    },
  });

  return (
    <Card className="space-y-3 p-5">
      <div>
        <h2 className="text-sm font-semibold text-fg">{localize(locale, "Agent 示例", "Agent example")}</h2>
        <p className="mt-1 text-xs text-fg-muted">
          {localize(locale, "统计文本的字符数和行数，并记录一次工作区调用。", "Count characters and lines in text and record the call in workspace usage.")}
        </p>
      </div>
      <form className="space-y-2" onSubmit={(event) => {
        event.preventDefault();
        if (text && !run.isPending) run.mutate(text);
      }}>
        <label className="block text-xs font-medium text-fg" htmlFor={inputId}>
          {localize(locale, "待统计的文本", "Text to analyze")}
        </label>
        <Textarea id={inputId} required maxLength={8000} rows={3} value={text} disabled={run.isPending}
          onChange={(event) => {
            setText(event.target.value);
            run.reset();
          }}
        />
        <Button size="sm" type="submit" disabled={!text || run.isPending}>
          {run.isPending ? localize(locale, "正在统计", "Analyzing") : localize(locale, "统计文本", "Analyze text")}
        </Button>
      </form>
      {run.isError && (
        <p className="text-xs text-delta-danger" role="alert">
          {localize(locale, "无法统计文本，请重试。", "Could not analyze the text. Try again.")}
        </p>
      )}
      {run.data && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <output className="flex gap-4 text-fg-secondary" htmlFor={inputId}>
            <span>{localize(locale, "字符数", "Characters")} {run.data.characters.toLocaleString(locale)}</span>
            <span>{localize(locale, "行数", "Lines")} {run.data.lines.toLocaleString(locale)}</span>
          </output>
          <Link className="font-medium text-accent hover:underline" to="/usage">
            {localize(locale, "查看用量", "View usage")}
          </Link>
        </div>
      )}
    </Card>
  );
}
