import { Monitor, Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/primitives";
import type { ShellLabels, ShellTheme } from "./types";

const ORDER: readonly ShellTheme[] = ["system", "light", "dark"];

export interface ThemeToggleProps {
  theme: ShellTheme;
  onChange: (theme: ShellTheme) => void;
  labels: ShellLabels;
  className?: string;
}

/** Icon button cycling system → light → dark. Persistence is the caller's concern. */
export function ThemeToggle({ theme, onChange, labels, className }: ThemeToggleProps) {
  const Icon = theme === "system" ? Monitor : theme === "dark" ? Moon : Sun;
  const label =
    theme === "system"
      ? labels.themeSystem
      : theme === "dark"
        ? labels.themeDark
        : labels.themeLight;

  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={() => onChange(ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length])}
      aria-label={label}
      title={label}
      className={className ?? "h-8 w-8 rounded-lg sm:h-7 sm:w-7"}
    >
      <Icon className="h-3.5 w-3.5" />
    </Button>
  );
}
