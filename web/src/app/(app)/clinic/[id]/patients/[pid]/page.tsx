"use client";

import { use } from "react";
import { VisitScreen } from "@/components/records/VisitScreen";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

export default function VisitPage({ params }: { params: Promise<{ id: string; pid: string }> }) {
  const { id, pid } = use(params);
  const mine = useApi<MyFacility[]>("me/facilities");
  const doctorId = mine.data?.find((f) => f.id === Number(id))?.doctor_id;
  return <VisitScreen facilityId={Number(id)} patientId={Number(pid)} doctorId={doctorId} />;
}
