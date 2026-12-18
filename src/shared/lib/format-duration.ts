export function formatDuration(minutes: number): string {
  if (!Number.isFinite(minutes) || minutes <= 0) {
    return "0 daqiqa";
  }

  const total = Math.floor(minutes);

  const days = Math.floor(total / 1440);
  const hours = Math.floor((total % 1440) / 60);
  const remaining = total % 60;

  const parts: string[] = [];

  if (days > 0) parts.push(`${days} kun`);
  if (hours > 0) parts.push(`${hours} soat`);

  if (days === 0 && remaining > 0) {
    parts.push(`${remaining} daqiqa`);
  }

  return parts.join(" ") || "1 daqiqadan kam";
}
