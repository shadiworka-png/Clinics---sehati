"use client";

import { use } from "react";
import { DeskScreen } from "@/components/desk/DeskScreen";

export default function DeskPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <DeskScreen facilityId={Number(id)} />;
}
