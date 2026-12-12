import type { Metadata } from "next";
import { LegalPage } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "شروط الاستخدام" };
export const dynamic = "force-dynamic";

export default function TermsPage() {
  return <LegalPage which="terms" />;
}
