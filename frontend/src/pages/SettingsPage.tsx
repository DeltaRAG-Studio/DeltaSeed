import { useQuery } from "@tanstack/react-query";
import { Building2, Info, KeyRound, Mail, User, Users } from "lucide-react";
import { useEffect, useMemo } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { AboutTab } from "@/components/settings/AboutTab";
import { ApiTab } from "@/components/settings/ApiTab";
import { IdentityTab } from "@/components/settings/IdentityTab";
import { PlatformPolicyCard } from "@/components/settings/PlatformPolicyCard";
import { PlatformUsersTab } from "@/components/settings/PlatformUsersTab";
import { ProfileTab } from "@/components/settings/ProfileTab";
import { WorkspaceBillingCard } from "@/components/settings/WorkspaceBillingCard";
import { WorkspaceCard } from "@/components/settings/WorkspaceCard";
import { WorkspaceSsoCard } from "@/components/settings/WorkspaceSsoCard";
import {
  allowedSettingsTabs,
  isValidSettingsTab,
  settingsTabGate,
  type SettingsTabSlug,
} from "@/components/settings/settingsAccess";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { ErrorPage } from "@/pages/ErrorPage";
import { useAuthStore } from "@/stores/authStore";

const DEFAULT_TAB: SettingsTabSlug = "profile";

/**
 * Settings wiring: the tab list, who may open what, and what each tab renders.
 * The sections themselves live in `@/components/settings` and are reusable.
 */
export function SettingsPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { tab } = useParams<{ tab?: string }>();
  const { initialized, demoMode, currentUser } = useAuthStore();

  const actor = useMemo(
    () => ({ initialized, demoMode, currentUser }),
    [initialized, demoMode, currentUser],
  );

  // Identity is an optional module. Until health answers we assume it is there, so a
  // direct link does not flash a 404; a deployment that left it off loses the tab.
  const { data: health, isPending: healthPending } = useQuery({
    queryKey: ["system-health"],
    queryFn: () => api.getHealth(),
    staleTime: 60_000,
    retry: false,
  });
  const identityMounted = health ? Boolean(health.features?.includes("identity")) : true;

  const allowedTabs = useMemo(
    () => allowedSettingsTabs(actor).filter((slug) => slug !== "identity" || identityMounted),
    [actor, identityMounted],
  );
  const roleGate = settingsTabGate(tab, actor);
  const gate = roleGate === "allow" && tab === "identity" && !identityMounted ? "missing" : roleGate;
  const activeTab: SettingsTabSlug =
    gate === "allow" && isValidSettingsTab(tab) ? tab : DEFAULT_TAB;

  useEffect(() => {
    if (!tab) navigate(`/settings/${DEFAULT_TAB}`, { replace: true });
  }, [tab, navigate]);

  const handleTabChange = (next: string) => {
    if (isValidSettingsTab(next) && allowedTabs.includes(next)) {
      navigate(`/settings/${next}`);
    }
  };

  if (gate === "forbidden") {
    return <ErrorPage status={403} compact detail={t("error.adminRequiredDetail")} />;
  }
  if (gate === "missing") {
    return <ErrorPage status={404} compact />;
  }

  return (
    <div className="mx-auto w-full max-w-5xl space-y-5 px-3.5 py-4 sm:space-y-6 sm:px-6 sm:py-6">
      <div>
        <h1 className="text-lg font-semibold tracking-tight text-fg sm:text-xl">
          {t("settings.title")}
        </h1>
        <p className="mt-0.5 text-xs text-fg-muted">{t("settings.subtitle")}</p>
      </div>

      <Tabs value={activeTab} onValueChange={handleTabChange} className="space-y-5 sm:space-y-6">
        <TabsList className="no-scrollbar flex w-full overflow-x-auto sm:inline-flex sm:w-auto sm:flex-wrap">
          <TabsTrigger value="profile">
            <User className="h-3.5 w-3.5" /> {t("settings.tabProfile")}
          </TabsTrigger>
          <TabsTrigger value="workspace">
            <Building2 className="h-3.5 w-3.5" /> {t("settings.tabWorkspace")}
          </TabsTrigger>
          <TabsTrigger value="api">
            <KeyRound className="h-3.5 w-3.5" /> {t("settings.tabApi")}
          </TabsTrigger>
          {allowedTabs.includes("users") && (
            <TabsTrigger value="users">
              <Users className="h-3.5 w-3.5" /> {t("settings.tabUsers")}
            </TabsTrigger>
          )}
          {allowedTabs.includes("identity") && (
            <TabsTrigger value="identity">
              <Mail className="h-3.5 w-3.5" /> {t("settings.tabIdentity")}
            </TabsTrigger>
          )}
          <TabsTrigger value="about">
            <Info className="h-3.5 w-3.5" /> {t("settings.tabAbout")}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <ProfileTab />
        </TabsContent>

        <TabsContent value="workspace" className="space-y-5">
          <WorkspaceCard />
          {/* Both cards render nothing when the deployment did not mount the module. */}
          <WorkspaceSsoCard />
          <WorkspaceBillingCard />
        </TabsContent>

        <TabsContent value="api">
          <ApiTab />
        </TabsContent>

        {allowedTabs.includes("users") && (
          <TabsContent value="users" className="space-y-5">
            <PlatformUsersTab />
            <PlatformPolicyCard />
          </TabsContent>
        )}

        {allowedTabs.includes("identity") && (
          <TabsContent value="identity">
            <IdentityTab />
          </TabsContent>
        )}

        <TabsContent value="about">
          <AboutTab modules={health?.features} pending={healthPending} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
