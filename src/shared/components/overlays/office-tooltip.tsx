import type { ReactElement, ReactNode } from "react";
import * as Tooltip from "@radix-ui/react-tooltip";

interface OfficeTooltipProps {
  label: string;
  icon?: ReactNode;
  children: ReactElement;
  enabled?: boolean;
  side?: "top" | "right" | "bottom" | "left";
}

export function OfficeTooltipProvider({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <Tooltip.Provider
      delayDuration={180}
      skipDelayDuration={150}
      disableHoverableContent
    >
      {children}
    </Tooltip.Provider>
  );
}

export function OfficeTooltip({
  label,
  icon,
  children,
  enabled = true,
  side = "top",
}: OfficeTooltipProps) {
  if (!enabled) return children;

  return (
    <Tooltip.Root>

      <Tooltip.Trigger asChild>
        {children}
      </Tooltip.Trigger>

      <Tooltip.Portal>

        <Tooltip.Content
          side={side}
          align="center"
          sideOffset={12}
          collisionPadding={12}
          className="office-tooltip"
        >

          {icon && (
            <span
              aria-hidden="true"
              className="shrink-0 text-[#d0b273]"
            >
              {icon}
            </span>
          )}

          <span>{label}</span>

        </Tooltip.Content>

      </Tooltip.Portal>

    </Tooltip.Root>
  );
}
