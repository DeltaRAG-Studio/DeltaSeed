import { Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  Input,
} from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { ShellLabels } from "./types";

export interface WorkspacePlan {
  value: string;
  label: string;
}

export interface NewWorkspaceDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreate: (name: string, plan: string) => void;
  plans?: readonly WorkspacePlan[];
  /** Disables the submit button and shows a spinner while the request is in flight. */
  pending?: boolean;
  /** Server-side validation message, e.g. "name already taken". */
  error?: string | null;
  labels: ShellLabels;
}

/**
 * Create-workspace dialog. It collects a name and a plan and hands them to `onCreate`;
 * the caller owns the request, the optimistic update and the toast.
 */
export function NewWorkspaceDialog({
  open,
  onOpenChange,
  onCreate,
  plans = [{ value: "team", label: "Team" }],
  pending = false,
  error,
  labels,
}: NewWorkspaceDialogProps) {
  const [name, setName] = useState("");
  const [plan, setPlan] = useState(plans[0]?.value ?? "team");
  const wasOpen = useRef(false);

  // Reset once per opening — not on every render, which an inline `plans` array would cause.
  useEffect(() => {
    if (open && !wasOpen.current) {
      setName("");
      setPlan(plans[0]?.value ?? "team");
    }
    wasOpen.current = open;
  }, [open, plans]);

  const submit = () => {
    const trimmed = name.trim();
    if (!trimmed || pending) return;
    onCreate(trimmed, plan);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-sm rounded-2xl">
        <DialogHeader>
          <DialogTitle>{labels.createWorkspaceTitle}</DialogTitle>
          <DialogDescription>{labels.createWorkspaceDescription}</DialogDescription>
        </DialogHeader>

        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-fg-secondary">
              {labels.workspaceNameLabel}
            </span>
            <Input
              autoFocus
              value={name}
              placeholder={labels.workspaceNamePlaceholder}
              onChange={(event) => setName(event.target.value)}
            />
          </label>

          {plans.length > 1 && (
            <div className="space-y-1.5">
              <span className="text-xs font-medium text-fg-secondary">
                {labels.workspacePlanLabel}
              </span>
              <div className="flex flex-wrap gap-1.5">
                {plans.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    onClick={() => setPlan(option.value)}
                    aria-pressed={plan === option.value}
                    className={cn(
                      "cursor-pointer rounded-lg border px-2.5 py-1.5 text-xs transition-colors",
                      plan === option.value
                        ? "border-accent/40 bg-accent/10 font-medium text-accent"
                        : "border-hairline text-fg-secondary hover:border-hairline-strong hover:text-fg",
                    )}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {error && <p className="text-xs text-delta-danger">{error}</p>}

          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={pending}
              onClick={() => onOpenChange(false)}
            >
              {labels.cancel}
            </Button>
            <Button type="submit" variant="primary" size="sm" disabled={pending || !name.trim()}>
              {pending && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {pending ? labels.creating : labels.create}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
