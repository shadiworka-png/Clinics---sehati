import { NextResponse, type NextRequest } from "next/server";
import {
  API_URL,
  clearSessionCookies,
  isSameOrigin,
  readTokens,
  setSessionCookies,
  type Tokens,
} from "@/lib/server/session";

const ROUTES: Record<string, string> = {
  "otp-request": "/api/v1/auth/otp/request/",
  "otp-verify": "/api/v1/auth/otp/verify/",
  "2fa-setup": "/api/v1/auth/2fa/setup/",
  "2fa-verify": "/api/v1/auth/2fa/verify/",
  logout: "/api/v1/auth/logout/",
};

export async function POST(request: NextRequest, ctx: { params: Promise<{ action: string }> }) {
  const { action } = await ctx.params;
  const path = ROUTES[action];
  if (!path) return NextResponse.json({ detail: "not found" }, { status: 404 });
  if (!isSameOrigin(request)) return NextResponse.json({ detail: "forbidden" }, { status: 403 });

  const body = await request.text();
  const { access, refresh } = await readTokens();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const forwardedFor = request.headers.get("x-forwarded-for");
  if (forwardedFor) headers["X-Forwarded-For"] = forwardedFor;
  // 2FA step-up for an already signed-in user, and logout, use the session token.
  if (access && (action.startsWith("2fa") || action === "logout")) {
    headers.Authorization = `Bearer ${access}`;
  }
  const upstreamBody = action === "logout" ? JSON.stringify({ refresh: refresh ?? "" }) : body;

  const upstream = await fetch(`${API_URL}${path}`, {
    method: "POST",
    headers,
    body: upstreamBody,
    cache: "no-store",
  });
  const text = await upstream.text();
  let data: Record<string, unknown> = {};
  try {
    data = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    data = {};
  }

  if (action === "logout") {
    const response = NextResponse.json({ ok: true });
    clearSessionCookies(response);
    return response;
  }

  const { access: newAccess, refresh: newRefresh, ...rest } = data;
  const response = NextResponse.json(rest, { status: upstream.status });
  const retryAfter = upstream.headers.get("retry-after");
  if (retryAfter) response.headers.set("Retry-After", retryAfter);
  if (typeof newAccess === "string" && typeof newRefresh === "string") {
    setSessionCookies(response, { access: newAccess, refresh: newRefresh } as Tokens);
  }
  return response;
}
