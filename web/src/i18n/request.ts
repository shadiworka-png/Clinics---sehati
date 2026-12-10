import { getRequestConfig } from "next-intl/server";

// Sehati's UI is Arabic only (see docs/SPEC.md §4.2). All strings live in messages/ar.json.
export const locale = "ar";

export default getRequestConfig(async () => ({
  locale,
  timeZone: "Asia/Aden",
  messages: (await import("../../messages/ar.json")).default,
}));
