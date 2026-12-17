import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, ApiError } from "@/api/client";
import { Card, Input } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { useAuthStore } from "@/stores/authStore";

/** Platform-wide signup and workspace policy. Renders nothing for non-administrators. */
export function PlatformPolicyCard() {
  const { locale } = useI18n();
  const qc = useQueryClient();
  const isPlatformAdmin = useAuthStore((state) => state.currentUser?.role === "admin");

  const policyQuery = useQuery({
    queryKey: ["platform-policy"],
    queryFn: () => api.getPolicy(),
    enabled: isPlatformAdmin,
  });
  const policyMutation = useMutation({
    mutationFn: (payload: Parameters<typeof api.updatePolicy>[0]) => api.updatePolicy(payload),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["platform-policy"] });
      toast.success(localize(locale, "策略已保存", "Policy saved"));
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : String(err)),
  });

  const policy = policyQuery.data;
  if (!isPlatformAdmin) return null;

  return (
    <Card className="space-y-3 p-5">
      <h2 className="text-sm font-semibold text-fg">
        {localize(locale, "注册与工作区策略", "Signup & workspace policy")}
      </h2>
      {policy ? (
        <div className="space-y-2 text-xs">
          {[
            {
              key: "allow_open_signup" as const,
              label: localize(locale, "允许开放注册", "Allow open signup"),
              value: policy.allow_open_signup,
            },
            {
              key: "allow_workspace_creation" as const,
              label: localize(locale, "允许成员创建工作区", "Members may create workspaces"),
              value: policy.allow_workspace_creation,
            },
          ].map((row) => (
            <label key={row.key} className="flex items-center justify-between gap-3 border-b border-hairline py-1.5">
              <span className="text-fg-secondary">{row.label}</span>
              <input
                type="checkbox"
                className="h-4 w-4 accent-[var(--accent)]"
                checked={row.value}
                onChange={(event) => policyMutation.mutate({ [row.key]: event.target.checked })}
              />
            </label>
          ))}
          <div className="flex items-center justify-between gap-3 border-b border-hairline py-1.5">
            <span className="text-fg-secondary">
              {localize(locale, "会话有效期（小时）", "Session TTL (hours)")}
            </span>
            <Input
              type="number"
              min={1}
              max={720}
              defaultValue={policy.session_ttl_hours}
              className="h-7 w-20 text-xs"
              onBlur={(event) => {
                const value = Number(event.target.value);
                if (value && value !== policy.session_ttl_hours) {
                  policyMutation.mutate({ session_ttl_hours: value });
                }
              }}
            />
          </div>
          <div className="flex items-center justify-between gap-3 border-b border-hairline py-1.5">
            <span className="text-fg-secondary">
              {localize(locale, "默认注册角色", "Default signup role")}
            </span>
            <select
              className="h-7 rounded-md border border-hairline-strong bg-elevated px-2 text-xs text-fg"
              value={policy.default_signup_role}
              onChange={(event) =>
                policyMutation.mutate({
                  default_signup_role: event.target.value as "member" | "viewer" | "pending",
                })
              }
            >
              <option value="member">member</option>
              <option value="viewer">viewer</option>
              <option value="pending">pending</option>
            </select>
          </div>
        </div>
      ) : (
        <p className="text-xs text-fg-muted">…</p>
      )}
    </Card>
  );
}
