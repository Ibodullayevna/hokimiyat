import type { ReactNode } from "react";

const variants = {
  success: "bg-[#e2f1e8] text-[#276347]",
  warning: "bg-[#f6ecd6] text-[#846122]",
  danger: "bg-[#f9e7e6] text-[#a33e43]",
  info: "bg-[#e5eef6] text-[#365f86]",
  purple: "bg-[#eee8f7] text-[#70539d]",
  gold: "bg-[#f1e7d5] text-[#785823]",
  neutral: "bg-[#edf0eb] text-[#586960]",
  primary: "bg-[#dfede7] text-[#176b5f]",
};

interface OfficeBadgeProps {
  children: ReactNode;
  variant?: keyof typeof variants;
  dot?: boolean;
}

export function OfficeBadge({
  children,
  variant = "neutral",
  dot = false,
}: OfficeBadgeProps) {
  return (
    <span
      className={`inline-flex w-fit items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium leading-4 ${variants[variant]}`}
    >
      {dot && (
        <span className="size-1.5 shrink-0 rounded-full bg-current" />
      )}

      {children}
    </span>
  );
}
