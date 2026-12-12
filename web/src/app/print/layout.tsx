import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { readTokens } from "@/lib/server/session";

export const dynamic = "force-dynamic";

/** Print views: signed-in only, no navigation, white page. */
export default async function PrintLayout({ children }: { children: ReactNode }) {
  const { access, refresh } = await readTokens();
  if (!access && !refresh) redirect("/login");
  return <main className="min-h-dvh bg-white">{children}</main>;
}
