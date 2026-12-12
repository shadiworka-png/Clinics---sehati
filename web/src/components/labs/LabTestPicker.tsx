"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { TextField } from "@/components/ui";
import { api } from "@/lib/client";
import type { LabTest, Page } from "@/lib/types";

/** Search the test catalog by Arabic, English or code (typo tolerant) and pick one. */
export function LabTestPicker({
  onPick,
  exclude,
}: {
  onPick: (test: LabTest) => void;
  exclude: number[];
}) {
  const t = useTranslations("labs");
  const [q, setQ] = useState("");
  const [results, setResults] = useState<LabTest[]>([]);

  useEffect(() => {
    const query = q.trim();
    if (query.length < 2) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      api<Page<LabTest>>(`lab-tests?q=${encodeURIComponent(query)}`)
        .then((page) => {
          if (!cancelled) setResults(page.results);
        })
        .catch(() => undefined);
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [q]);

  const shown = q.trim().length < 2 ? [] : results.filter((r) => !exclude.includes(r.id));
  return (
    <div className="space-y-1">
      <TextField label={t("search")} value={q} onChange={(e) => setQ(e.target.value)} />
      {shown.length > 0 && (
        <ul className="max-h-60 overflow-y-auto rounded-xl border border-line" role="listbox">
          {shown.slice(0, 8).map((test) => (
            <li key={test.id}>
              <button
                type="button"
                role="option"
                aria-selected={false}
                className="flex min-h-11 w-full items-center gap-2 px-3 text-start hover:bg-brand-50"
                onClick={() => {
                  onPick(test);
                  setQ("");
                  setResults([]);
                }}
                data-testid="lab-test-option"
              >
                <span>{test.name_ar}</span>
                <span className="text-sm text-ink-muted" dir="ltr">
                  {test.code}
                </span>
                <span className="text-sm text-ink-muted">{test.sample}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
