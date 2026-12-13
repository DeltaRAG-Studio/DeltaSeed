import { cn } from "@/lib/utils";

interface BrandLogoProps {
  className?: string;
  alt?: string;
}

/**
 * Official StackSprout brand emblem (`/stacksprout-logo.svg`).
 * Automatically inverts ink color (`#000` -> `#fff`) when dark theme is active.
 */
export function BrandLogo({ className, alt = "StackSprout" }: BrandLogoProps) {
  return (
    <img
      src="/stacksprout-logo.svg"
      alt={alt}
      draggable={false}
      className={cn(
        "select-none object-contain transition-[filter] duration-200 dark:invert",
        className,
      )}
    />
  );
}
