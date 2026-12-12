import type { Metadata } from "next";
import { LegalPage } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "سياسة الخصوصية" };
export const dynamic = "force-dynamic";

export default function PrivacyPage() {
  return <LegalPage which="privacy" />;
}
