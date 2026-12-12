import "server-only";
import type { Legal } from "./types";

export type CheckState = "ok" | "fail";
export type Health =
  | { reachable: true; status: "ok" | "degraded"; checks: Record<string, CheckState> }
  | { reachable: false };

const API_URL = process.env.API_INTERNAL_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "";

/** Fetch backend health. Never throws: an unreachable API is a state the UI shows. */
export async function getHealth(timeoutMs = 3000): Promise<Health> {
  if (!API_URL) return { reachable: false };
  try {
    const response = await fetch(`${API_URL}/api/health/`, {
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });
    const body = (await response.json()) as {
      status: "ok" | "degraded";
      checks: Record<string, CheckState>;
    };
    return { reachable: true, status: body.status, checks: body.checks };
  } catch {
    return { reachable: false };
  }
}

/** The terms, privacy policy and record-sharing texts. Null when the API is unreachable. */
export async function getLegal(): Promise<Legal | null> {
  if (!API_URL) return null;
  try {
    const response = await fetch(`${API_URL}/api/v1/legal/`, {
      next: { revalidate: 300 },
      signal: AbortSignal.timeout(5000),
    });
    return response.ok ? ((await response.json()) as Legal) : null;
  } catch {
    return null;
  }
}
