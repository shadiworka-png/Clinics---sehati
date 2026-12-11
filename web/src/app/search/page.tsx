import { Suspense } from "react";
import { PageShell } from "@/components/PageShell";
import { PublicNav } from "@/components/PublicNav";
import { SearchView } from "@/components/patient/SearchView";

export default function SearchPage() {
  return (
    <PageShell nav={<PublicNav />}>
      <Suspense>
        <SearchView />
      </Suspense>
    </PageShell>
  );
}
