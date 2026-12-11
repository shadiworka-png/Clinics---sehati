import { NextResponse, type NextRequest } from "next/server";
import {
  API_URL,
  clearSessionCookies,
  isSameOrigin,
  readTokens,
  refreshTokens,
  setSessionCookies,
  type Tokens,
} from "@/lib/server/session";

/**
 * Authenticated proxy: /api/backend/<path> -> backend /api/v1/<path>/ with the session token.
 * Refreshes the access token once on 401 and rotates the cookies.
 */
async function handle(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  if (!isSameOrigin(request)) return NextResponse.json({ detail: "forbidden" }, { status: 403 });
  const { path } = await ctx.params;
  if (path.some((segment) => segment === ".." || segment.includes("/"))) {
    return NextResponse.json({ detail: "bad path" }, { status: 400 });
  }
  const target = `${API_URL}/api/v1/${path.map(encodeURIComponent).join("/")}/${request.nextUrl.search}`;
  const body =
    request.method === "GET" || request.method === "HEAD"
      ? undefined
      : Buffer.from(await request.arrayBuffer());
  const contentType = request.headers.get("content-type");
  const forwardedFor = request.headers.get("x-forwarded-for");
  const ifNoneMatch = request.headers.get("if-none-match");

  const send = (access?: string) => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (contentType) headers["Content-Type"] = contentType;
    if (access) headers.Authorization = `Bearer ${access}`;
    if (forwardedFor) headers["X-Forwarded-For"] = forwardedFor;
    if (ifNoneMatch) headers["If-None-Match"] = ifNoneMatch;
    return fetch(target, { method: request.method, headers, body, cache: "no-store" });
  };

  const tokens = await readTokens();
  let upstream = await send(tokens.access);
  let rotated: Tokens | null = null;
  if (upstream.status === 401 && tokens.refresh) {
    rotated = await refreshTokens(tokens.refresh);
    if (rotated) upstream = await send(rotated.access);
  }

  const passHeaders = new Headers();
  for (const name of [
    "content-type",
    "content-disposition",
    "retry-after",
    "cache-control",
    "etag",
  ]) {
    const value = upstream.headers.get(name);
    if (value) passHeaders.set(name, value);
  }
  passHeaders.set("X-Content-Type-Options", "nosniff");
  const response = new NextResponse(upstream.status === 304 ? null : upstream.body, {
    status: upstream.status,
    headers: passHeaders,
  });
  if (rotated) setSessionCookies(response, rotated);
  else if (upstream.status === 401) clearSessionCookies(response);
  return response;
}

export { handle as DELETE, handle as GET, handle as PATCH, handle as POST, handle as PUT };
