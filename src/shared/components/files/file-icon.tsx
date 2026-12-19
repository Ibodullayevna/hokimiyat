import {
  FileText,
  FileSpreadsheet,
  FileImage,
  File,
} from "lucide-react";

interface FileIconProps {
  name: string;
  size?: "sm" | "md" | "lg";
}

const sizes = {
  sm: "size-9 rounded-xl",
  md: "size-11 rounded-[14px]",
  lg: "size-14 rounded-[18px]",
};

export function FileIcon({
  name,
  size = "md",
}: FileIconProps) {
  const extension = name.split(".").pop()?.toLowerCase();

  const config =
    extension === "pdf"
      ? {
          icon: FileText,
          style: "bg-[#f9e7e5] text-[#b74e48]",
        }
      : extension === "xlsx"
        ? {
            icon: FileSpreadsheet,
            style: "bg-[#e1f0e7] text-[#28734f]",
          }
        : extension === "docx"
          ? {
              icon: FileText,
              style: "bg-[#e5edf8] text-[#426ca7]",
            }
          : ["png", "jpg", "jpeg", "heic"].includes(extension ?? "")
            ? {
                icon: FileImage,
                style: "bg-[#eee8f6] text-[#7955a1]",
              }
            : {
                icon: File,
                style: "bg-muted text-muted-foreground",
              };

  const Icon = config.icon;

  return (
    <div
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center ${sizes[size]} ${config.style}`}
    >
      <Icon
        size={size === "lg" ? 27 : size === "sm" ? 17 : 21}
        strokeWidth={1.7}
      />
    </div>
  );
}
