import { ArrowUpRight, CheckCircle2, Download } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { RepositoryStarLink } from "@/components/ui/RepositoryStarLink";
import { Badge, Button } from "@/components/ui/primitives";
import { useI18n, type MessageKey } from "@/i18n";
import { usePwaStore } from "@/stores/pwaStore";
import { APP_VERSION, GITHUB_REPO_URL } from "./aboutContent";

const technologies = ["FastAPI", "React 19", "Tailwind 4", "PostgreSQL / SQLite", "PWA"];

/** What this template actually ships on. Keep it honest — add a row when you add a dependency. */
const projects: readonly (readonly [string, string, MessageKey])[] = [
  ["React", "https://react.dev", "about.creditsInterface"],
  ["FastAPI", "https://github.com/fastapi/fastapi", "about.creditsApi"],
  ["Tailwind CSS", "https://tailwindcss.com", "about.creditsStyling"],
  ["Vite", "https://vite.dev", "about.creditsBuild"],
  ["TanStack Query", "https://tanstack.com/query", "about.creditsQuery"],
  ["Radix UI", "https://www.radix-ui.com", "about.creditsPrimitives"],
  ["Zustand", "https://zustand-demo.pmnd.rs", "about.creditsState"],
  ["Lucide", "https://lucide.dev", "about.creditsIcons"],
  ["PostgreSQL", "https://www.postgresql.org", "about.creditsStorage"],
  ["SQLite", "https://sqlite.org", "about.creditsStorage"],
];

/**
 * About: what this deployment is running.
 *
 * Version and licence come from the repository, the module list comes from the server,
 * so the page never claims a capability the deployment did not mount. A product built
 * on the template replaces the description and the credits; the layout stays.
 */
export function AboutTab({ modules, pending }: { modules?: string[]; pending: boolean }) {
  const { t } = useI18n();
  const isStandalone = usePwaStore((state) => state.isStandalone);
  const deferredPrompt = usePwaStore((state) => state.deferredPrompt);
  const isIosSafari = usePwaStore((state) => state.isIosSafari);
  const promptInstall = usePwaStore((state) => state.promptInstall);
  const canInstallPwa = !isStandalone && (Boolean(deferredPrompt) || isIosSafari);

  return (
    <div className="min-w-0 space-y-6 pb-6">
      <section className="overflow-hidden rounded-2xl border border-hairline bg-card">
        <div className="space-y-4 p-4 sm:p-6">
          <div className="flex items-center gap-3">
            <div className="flex size-12 shrink-0 items-center justify-center rounded-xl border border-hairline bg-sidebar">
              <BrandLogo className="size-8" />
            </div>
            <div className="min-w-0">
              <h2 className="text-xl font-semibold tracking-tight text-fg">StackSprout</h2>
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <Badge className="font-mono">v{APP_VERSION}</Badge>
                <Badge className="font-mono">Apache-2.0</Badge>
              </div>
            </div>
          </div>
          <p className="max-w-prose text-sm leading-relaxed text-fg-secondary">
            {t("about.description")}
          </p>
          <div className="flex flex-wrap items-center gap-1.5">
            {technologies.map((technology) => (
              <Badge key={technology} className="font-mono text-[10px]">
                {technology}
              </Badge>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <RepositoryStarLink detailed />
            <a
              href={`${GITHUB_REPO_URL}/blob/main/CHANGELOG.md`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-8 items-center gap-1.5 rounded-lg border border-hairline bg-card/80 px-3 text-xs font-medium text-fg-secondary transition-colors hover:border-hairline-strong hover:text-fg"
            >
              {t("about.changelog")}
              <ArrowUpRight className="size-3 opacity-70" aria-hidden="true" />
            </a>
            {isStandalone ? (
              <Badge className="h-7 gap-1.5 border-delta-reused/30 bg-delta-reused/10 px-2.5 text-delta-reused">
                <CheckCircle2 className="size-3.5" />
                {t("pwa.installed")}
              </Badge>
            ) : canInstallPwa ? (
              <Button type="button" variant="secondary" size="sm" onClick={() => void promptInstall()}>
                <Download className="size-3.5 text-delta-shifted" />
                {t("pwa.installApp")}
              </Button>
            ) : null}
          </div>
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-hairline bg-card p-4">
        <div>
          <h3 className="text-sm font-semibold text-fg">{t("about.modulesTitle")}</h3>
          <p className="mt-0.5 text-xs text-fg-muted">{t("about.modulesSub")}</p>
        </div>
        {!modules ? (
          <p role="status" className="text-xs text-fg-muted">
            {t(pending ? "common.loading" : "about.modulesUnavailable")}
          </p>
        ) : modules.length > 0 ? (
          <div className="flex flex-wrap gap-1.5">
            {modules.map((key) => (
              <Badge key={key} className="font-mono text-[11px]">
                {key}
              </Badge>
            ))}
          </div>
        ) : (
          <p className="text-xs text-fg-muted">{t("about.modulesNone")}</p>
        )}
      </section>

      <section aria-labelledby="open-source-title" className="space-y-3 border-t border-hairline pt-5">
        <h3 id="open-source-title" className="text-sm font-semibold text-fg">
          {t("about.creditsTitle")}
        </h3>
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {projects.map(([name, url, description]) => (
            <li key={name} className="min-w-0 rounded-lg border border-hairline bg-card p-3">
              <a
                href={url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-medium text-fg hover:underline"
              >
                {name}
                <ArrowUpRight className="size-3 shrink-0" />
              </a>
              <p className="mt-1 text-[11px] text-fg-muted">{t(description)}</p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
