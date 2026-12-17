import { useMutation } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/api/client";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { useAuthStore } from "@/stores/authStore";

/** Rename the active workspace. Only a workspace administrator may save. */
export function WorkspaceCard() {
  const { locale } = useI18n();
  const { currentUser, activeTenant, refresh } = useAuthStore();
  const isWorkspaceAdmin = currentUser?.role === "admin";
  const tenantId = activeTenant?.tenant_id ?? "default";

  const [workspaceName, setWorkspaceName] = useState(activeTenant?.name ?? "");
  useEffect(() => {
    setWorkspaceName(activeTenant?.name ?? "");
  }, [activeTenant?.tenant_id, activeTenant?.name]);

  const renameMutation = useMutation({
    mutationFn: () => api.updateTenant(tenantId, { name: workspaceName.trim() }),
    onSuccess: async () => {
      await refresh();
      toast.success(localize(locale, "工作区已更新", "Workspace updated"));
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : String(err)),
  });

  return (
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
          disabled={
            !isWorkspaceAdmin
            || !workspaceName.trim()
            || workspaceName.trim() === activeTenant?.name
            || renameMutation.isPending
          }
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
  );
}
