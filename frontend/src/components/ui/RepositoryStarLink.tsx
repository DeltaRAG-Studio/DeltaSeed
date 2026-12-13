import { ArrowUpRight, Star } from "lucide-react";
import { GITHUB_REPO_URL } from "@/components/settings/aboutContent";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils";

/**
 * A plain link to the repository. DeltaRAG Studio showed a live star count here, which
 * needed a backend endpoint this template does not have; the pill keeps its shape and
 * simply links out.
 */
export function RepositoryStarLink({ detailed = false }: { detailed?: boolean }) {
  const { t } = useI18n();
  return (
    <a
      href={GITHUB_REPO_URL}
      target="_blank"
      rel="noreferrer"
      aria-label={t("about.starOnGithub")}
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 border border-hairline bg-card/80 font-medium text-fg-secondary transition-colors hover:border-hairline-strong hover:text-fg",
        detailed
          ? "min-h-8 rounded-lg px-3 text-xs"
          : "h-6 rounded-full px-2 text-[11px] shadow-2xs dark:border-white/12 dark:bg-white/[0.05] dark:text-neutral-300 dark:hover:text-white",
      )}
    >
      <Star className={cn("text-amber-500", detailed ? "size-3.5" : "size-3")} />
      <span>{detailed ? t("about.starOnGithub") : "GitHub"}</span>
      {detailed && <ArrowUpRight className="size-3 shrink-0 opacity-70" />}
    </a>
  );
}
