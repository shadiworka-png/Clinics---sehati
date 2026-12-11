import { Suspense } from "react";
import { LoginFlow } from "@/components/auth/LoginFlow";
import { PageShell } from "@/components/PageShell";

export default function LoginPage() {
  return (
    <PageShell>
      <Suspense>
        <LoginFlow />
      </Suspense>
    </PageShell>
  );
}
