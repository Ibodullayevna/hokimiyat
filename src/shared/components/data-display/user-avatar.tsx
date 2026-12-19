interface UserAvatarProps {
  name: string;
  size?: "sm" | "md" | "lg";
  active?: boolean;
}

const colors = [
  ["#deede6", "#27654d"],
  ["#f3e8d3", "#906b31"],
  ["#e5edf7", "#426d9b"],
  ["#eee7f6", "#7753a2"],
  ["#f6e5e4", "#a65455"],
  ["#dfeeee", "#2f7475"],
];

export function UserAvatar({
  name,
  size = "md",
  active,
}: UserAvatarProps) {
  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word.charAt(0).toUpperCase())
    .join("");

  const index = Array.from(name).reduce(
    (sum, letter) => sum + letter.charCodeAt(0),
    0,
  ) % colors.length;

  const sizes = {
    sm: "size-9 text-xs",
    md: "size-11 text-sm",
    lg: "size-16 text-lg",
  };

  return (
    <div
      aria-hidden="true"
      className={`relative flex shrink-0 items-center justify-center rounded-full font-semibold ${sizes[size]}`}
      style={{
        backgroundColor: colors[index][0],
        color: colors[index][1],
      }}
    >
      {initials}

      {active !== undefined && (
        <span
          className={`absolute bottom-0 right-0 size-3 rounded-full border-2 border-card ${
            active ? "bg-[#419671]" : "bg-[#aab5ae]"
          }`}
        />
      )}
    </div>
  );
}
