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
