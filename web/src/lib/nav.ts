/** Only same-site paths are accepted as a place to go back to (no "//host" or "/\host"). */
export function safeNext(value: string | null): string | null {
  if (!value || !value.startsWith("/")) return null;
  if (value.startsWith("//") || value.startsWith("/\\")) return null;
  return value;
}
