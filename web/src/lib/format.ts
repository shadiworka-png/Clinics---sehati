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
