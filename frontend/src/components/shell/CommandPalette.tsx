import * as DialogPrimitive from "@radix-ui/react-dialog";
import { Command } from "cmdk";
import { Search } from "lucide-react";
import { useMemo } from "react";
import type { ShellCommand, ShellLabels } from "./types";

export interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  commands: readonly ShellCommand[];
  labels: ShellLabels;
  placeholder?: string;
}

/**
 * ⌘K palette driven entirely by the `commands` array. The shell owns no data fetching,
 * so a product adds its own entries (navigation, records, actions) without touching it.
 */
export function CommandPalette({
  open,
  onOpenChange,
  commands,
  labels,
  placeholder,
}: CommandPaletteProps) {
  const groups = useMemo(() => {
    const ordered: string[] = [];
    const byGroup = new Map<string, ShellCommand[]>();
    for (const command of commands) {
      if (!byGroup.has(command.group)) {
        ordered.push(command.group);
        byGroup.set(command.group, []);
      }
      byGroup.get(command.group)!.push(command);
    }
    return ordered.map((group) => ({ group, items: byGroup.get(group)! }));
  }, [commands]);

  const run = (command: ShellCommand) => {
    onOpenChange(false);
    command.onSelect();
  };

  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="dialog-overlay-anim fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px]" />
        <DialogPrimitive.Content className="dialog-content-anim fixed left-1/2 top-[12%] z-50 w-[calc(100vw-1.5rem)] max-w-lg -translate-x-1/2 overflow-hidden rounded-xl border border-hairline-strong bg-elevated shadow-2xl focus:outline-none sm:top-[38%] sm:-translate-y-1/2">
          <DialogPrimitive.Title className="sr-only">
            {labels.commandPalette}
          </DialogPrimitive.Title>
          <Command className="flex flex-col">
            <div className="flex items-center border-b border-hairline px-3">
              <Search className="mr-2 h-4 w-4 shrink-0 text-fg-muted" />
              <Command.Input
                autoFocus
                placeholder={placeholder ?? labels.search}
                className="h-11 w-full bg-transparent text-base text-fg placeholder:text-fg-muted focus:outline-none sm:text-[13px]"
              />
              <kbd className="hidden rounded border border-hairline bg-sidebar px-1.5 py-0.5 font-mono text-[10px] text-fg-muted sm:inline">
                ESC
              </kbd>
            </div>

            <Command.List className="max-h-[min(340px,56dvh)] overflow-y-auto p-1.5 text-xs">
              <Command.Empty className="py-8 text-center text-fg-muted">
                {labels.noResults}
              </Command.Empty>

              {groups.map(({ group, items }) => (
                <Command.Group
                  key={group}
                  heading={group}
                  className="mt-1 px-1.5 py-1 text-[10px] font-medium uppercase tracking-wider text-fg-muted"
                >
                  {items.map((command) => {
                    const Icon = command.icon;
                    return (
                      <Command.Item
                        key={command.id}
                        value={`${command.label} ${command.keywords ?? ""}`}
                        onSelect={() => run(command)}
                        className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-2 text-[13px] text-fg aria-selected:bg-muted"
                      >
                        {Icon && <Icon className="h-3.5 w-3.5 shrink-0 text-fg-muted" />}
                        <span className="truncate">{command.label}</span>
                        {command.hint && (
                          <span className="ml-auto shrink-0 font-mono text-[10px] text-fg-muted">
                            {command.hint}
                          </span>
                        )}
                      </Command.Item>
                    );
                  })}
                </Command.Group>
              ))}
            </Command.List>
          </Command>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
