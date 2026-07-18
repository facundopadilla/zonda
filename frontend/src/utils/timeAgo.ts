/**
 * Formats an ISO-8601 UTC timestamp into a short Spanish (Argentina) relative
 * time string, e.g. "hace 12 min", "hace 3 h", "hace 2 d".
 */
export function timeAgo(isoDate: string, now: Date = new Date()): string {
  const then = new Date(isoDate).getTime();
  const diffMs = now.getTime() - then;
  const diffSec = Math.floor(diffMs / 1000);

  if (diffSec < 5) return "recién";
  if (diffSec < 60) return `hace ${diffSec} seg`;

  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `hace ${diffMin} min`;

  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `hace ${diffHours} h`;

  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 30) return `hace ${diffDays} d`;

  const diffMonths = Math.floor(diffDays / 30);
  if (diffMonths < 12) return `hace ${diffMonths} mes${diffMonths > 1 ? "es" : ""}`;

  const diffYears = Math.floor(diffMonths / 12);
  return `hace ${diffYears} año${diffYears > 1 ? "s" : ""}`;
}
