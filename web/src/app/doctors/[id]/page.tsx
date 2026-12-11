import { notFound } from "next/navigation";
import { PageShell } from "@/components/PageShell";
import { PublicNav } from "@/components/PublicNav";
import { DoctorView } from "@/components/patient/DoctorView";
import { readTokens } from "@/lib/server/session";

export const dynamic = "force-dynamic";

export default async function DoctorPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const { access, refresh } = await readTokens();
  return (
    <PageShell nav={<PublicNav />}>
      <DoctorView id={Number(id)} signedIn={Boolean(access || refresh)} />
    </PageShell>
  );
}
