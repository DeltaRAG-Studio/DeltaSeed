import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CreditCard, ExternalLink } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/api/client";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { useI18n } from "@/i18n";
import { localize } from "@/lib/copy";
import { useAuthStore } from "@/stores/authStore";

/**
 * Workspace billing.
 *
 * Renders nothing unless the deployment mounted the billing module, so a project that
 * never configures Stripe shows no dead card. The plan displayed here is whatever the
 * signed webhook last granted: this card only starts Checkout and the Billing Portal,
 * it never sets a plan.
 */
export function WorkspaceBillingCard() {
  const { locale } = useI18n();
  const qc = useQueryClient();
  const { activeTenant, refresh } = useAuthStore();
  const tenantId = activeTenant?.tenant_id ?? "";

  const { data, isLoading } = useQuery({
    queryKey: ["workspace-billing", tenantId],
    queryFn: () => api.getWorkspaceBilling(tenantId),
    enabled: Boolean(tenantId),
    // A 404 means the deployment did not enable the feature at all.
    retry: false,
  });

  // Checkout and the Billing Portal come back to /settings with a marker.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const marker = params.get("billing");
    if (!marker) return;
    if (marker === "success") {
      toast.success(localize(locale, "订阅已更新。", "Subscription updated."));
    } else {
      toast.info(localize(locale, "已取消，没有产生任何费用。", "Cancelled — nothing was charged."));
    }
    void qc.invalidateQueries({ queryKey: ["workspace-billing", tenantId] });
    void refresh();
    params.delete("billing");
    const rest = params.toString();
    window.history.replaceState(
      {},
      "",
      rest ? `${window.location.pathname}?${rest}` : window.location.pathname,
    );
  }, [locale, qc, refresh, tenantId]);

  const onError = (err: unknown) =>
    toast.error(err instanceof ApiError ? err.message : String(err));

  const checkout = useMutation({
    mutationFn: (plan: string) => api.startBillingCheckout(tenantId, plan),
    onSuccess: (res) => window.location.assign(res.url),
    onError,
  });

  const portal = useMutation({
    mutationFn: () => api.openBillingPortal(tenantId),
    onSuccess: (res) => window.location.assign(res.url),
    onError,
  });

  if (!data && (isLoading || !tenantId)) return null;
  if (!data) return null;

  const periodEnd = data.current_period_end
    ? new Date(data.current_period_end).toLocaleDateString(locale)
    : "";

  return (
    <Card className="space-y-3 p-5">
      <div className="flex flex-wrap items-center gap-2">
        <CreditCard className="h-4 w-4 text-fg-muted" />
        <h2 className="text-sm font-semibold text-fg">
          {localize(locale, "订阅与账单", "Billing")}
        </h2>
        <Badge>{data.plan}</Badge>
        {data.status && <Badge>{data.status}</Badge>}
      </div>

      <p className="text-[11px] leading-relaxed text-fg-muted">
        {localize(
          locale,
          "套餐由 Stripe 的订阅状态决定：订阅生效后自动授予，终止后回落到免费套餐。",
          "The plan follows the Stripe subscription: an active subscription grants it, a cancelled one falls back to the free plan.",
        )}
      </p>

      {data.payment_failed_at && (
        <p className="flex items-start gap-2 rounded-lg border border-hairline bg-sidebar/50 px-3 py-2 text-[11px] text-fg-muted">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {localize(
            locale,
            "最近一次扣款失败，请在账单门户中更新支付方式。",
            "The last payment failed — update the payment method in the billing portal.",
          )}
        </p>
      )}

      {(periodEnd || data.cancel_at_period_end) && (
        <p className="text-[11px] text-fg-muted">
          {data.cancel_at_period_end
            ? localize(
                locale,
                `订阅将在 ${periodEnd} 结束后取消。`,
                `The subscription ends on ${periodEnd}.`,
              )
            : localize(locale, `当前周期结束于 ${periodEnd}。`, `Current period ends on ${periodEnd}.`)}
        </p>
      )}

      {data.can_manage ? (
        <div className="flex flex-wrap items-center gap-2">
          {data.purchasable_plans.map((plan) => (
            <Button
              key={plan}
              size="sm"
              variant={plan === data.plan ? "secondary" : "primary"}
              disabled={checkout.isPending || (plan === data.plan && data.status === "active")}
              onClick={() => checkout.mutate(plan)}
            >
              {plan === data.plan
                ? localize(locale, `当前套餐：${plan}`, `Current plan: ${plan}`)
                : localize(locale, `切换到 ${plan}`, `Switch to ${plan}`)}
            </Button>
          ))}
          {data.has_customer && (
            <Button
              size="sm"
              variant="ghost"
              disabled={portal.isPending}
              onClick={() => portal.mutate()}
            >
              <ExternalLink className="h-3.5 w-3.5" />
              {localize(locale, "管理账单", "Manage billing")}
            </Button>
          )}
        </div>
      ) : (
        <p className="text-[11px] text-fg-muted">
          {localize(locale, "仅工作区管理员可以管理账单。", "Only workspace administrators can manage billing.")}
        </p>
      )}
    </Card>
  );
}
