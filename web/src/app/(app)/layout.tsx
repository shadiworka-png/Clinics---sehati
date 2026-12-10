import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { AppNav } from "@/components/AppNav";
import { PageShell } from "@/components/PageShell";
import { readTokens } from "@/lib/server/session";

export const dynamic = "force-dynamic";

export default async function AppLayout({ children }: { children: ReactNode }) {
  const { access, refresh } = await readTokens();
  if (!access && !refresh) redirect("/login");
  return <PageShell nav={<AppNav />}>{children}</PageShell>;
}
