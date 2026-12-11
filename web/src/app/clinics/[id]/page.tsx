import { notFound } from "next/navigation";
import { PageShell } from "@/components/PageShell";
import { PublicNav } from "@/components/PublicNav";
import { FacilityView } from "@/components/patient/FacilityView";

export default async function ClinicPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  return (
    <PageShell nav={<PublicNav />}>
      <FacilityView id={Number(id)} />
    </PageShell>
  );
}
