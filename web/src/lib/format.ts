export function formatYER(amount: number): string {
  return new Intl.NumberFormat("ar-YE", { numberingSystem: "latn" }).format(amount);
}

export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat("ar-YE", {
    dateStyle: "medium",
    timeZone: "Asia/Aden",
    numberingSystem: "latn",
  }).format(new Date(iso));
}

const ADEN = "Asia/Aden";

/** Today's date (YYYY-MM-DD) in Yemen, whatever the device's time zone. */
export function todayInAden(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: ADEN }).format(new Date());
}

/** Adds whole days to a YYYY-MM-DD date. */
export function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Short Arabic label for a YYYY-MM-DD date, e.g. "الأحد 13/12". */
export function dayLabel(isoDate: string): string {
  const d = new Date(`${isoDate}T12:00:00Z`);
  const weekday = new Intl.DateTimeFormat("ar-YE", { weekday: "long", timeZone: "UTC" }).format(d);
  return `${weekday} ${d.getUTCDate()}/${d.getUTCMonth() + 1}`;
}

/**
 * A clock time in plain 12-hour Arabic, e.g. "9:30 صباحاً" or "4:15 مساءً".
 * Accepts "HH:MM" or "HH:MM:SS" (24-hour, as the API sends it).
 */
export function formatTime(hhmm: string | null | undefined): string {
  if (!hhmm) return "";
  const [hText = "", mText = ""] = hhmm.split(":");
  const h = Number.parseInt(hText, 10);
  const m = Number.parseInt(mText, 10);
  if (Number.isNaN(h) || Number.isNaN(m)) return hhmm;
  const period = h < 12 ? "صباحاً" : "مساءً";
  const hour = h % 12 === 0 ? 12 : h % 12;
  return `${hour}:${String(m).padStart(2, "0")} ${period}`;
}

/** "from–to" working hours, e.g. "8:00 صباحاً – 2:00 مساءً". */
export function formatTimeRange(start: string, end: string): string {
  return `${formatTime(start)} – ${formatTime(end)}`;
}

/** Date and 12-hour time of an ISO moment in Yemen, e.g. "12 ديسمبر 2026، 9:30 صباحاً". */
export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  const hhmm = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: ADEN,
  }).format(d);
  return `${formatDate(iso)}، ${formatTime(hhmm)}`;
}
