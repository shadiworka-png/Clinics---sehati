"use client";

/** Browser-side API helper. Talks only to our own Next.js server (/api/...). */

export class ApiError extends Error {
  constructor(
    public status: number,
    public data: Record<string, unknown>,
  ) {
    super(typeof data.detail === "string" ? data.detail : `HTTP ${status}`);
  }

  /** First human-readable message from a DRF error body. */
  get firstMessage(): string | undefined {
    if (typeof this.data.detail === "string") return this.data.detail;
    for (const value of Object.values(this.data)) {
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
      if (typeof value === "string") return value;
    }
    return undefined;
  }
}

type Options = { method?: string; json?: unknown; form?: FormData };

async function request<T>(url: string, { method = "GET", json, form }: Options = {}): Promise<T> {
  const headers: Record<string, string> = { "x-sehati-csrf": "1" };
  let body: BodyInit | undefined;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = form;
  }
  const response = await fetch(url, { method, headers, body, credentials: "same-origin" });
  if (response.status === 401 && url.startsWith("/api/backend/")) {
    // Outside React: a hard navigation also drops any stale client state.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign("/login");
  }
  const text = response.status === 204 ? "" : await response.text();
  const data = text ? (JSON.parse(text) as unknown) : {};
  if (!response.ok) throw new ApiError(response.status, data as Record<string, unknown>);
  return data as T;
}

export const api = <T>(path: string, options?: Options) =>
  request<T>(`/api/backend/${path.replace(/^\/+/, "")}`, options);

export const session = <T>(action: string, json: unknown = {}) =>
  request<T>(`/api/session/${action}`, { method: "POST", json });
