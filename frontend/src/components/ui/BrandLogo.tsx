import { cn } from "@/lib/utils";

interface BrandLogoProps {
  className?: string;
  alt?: string;
}

/**
 * Official DeltaSeed brand emblem (`/deltaseed-logo.png`): a delta triangle
 * with an emerald sprout growing from a seed on a light rounded tile.
 */
export function BrandLogo({ className, alt = "DeltaSeed" }: BrandLogoProps) {
  return (
    <img
      src="/deltaseed-logo.png"
      alt={alt}
      draggable={false}
      className={cn("select-none object-contain", className)}
    />
  );
}
