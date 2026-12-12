"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { TextField } from "@/components/ui";
import { api } from "@/lib/client";
import type { Icd10 } from "@/lib/types";

/** Search ICD-10 by Arabic, English or code (typo tolerant on the server) and pick one. */
export function Icd10Picker({
  onPick,
  exclude,
}: {
  onPick: (c: Icd10) => void;
  exclude: string[];
}) {
  const t = useTranslations("visit");
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Icd10[]>([]);

  useEffect(() => {
    const query = q.trim();
    if (query.length < 2) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      api<Icd10[] | { results: Icd10[] }>(`icd10?q=${encodeURIComponent(query)}`)
        .then((data) => {
          if (!cancelled) setResults(Array.isArray(data) ? data : data.results);
        })
        .catch(() => undefined);
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [q]);

  const shown = q.trim().length < 2 ? [] : results.filter((r) => !exclude.includes(r.code));
  return (
    <div className="space-y-1">
      <TextField label={t("icdSearch")} value={q} onChange={(e) => setQ(e.target.value)} />
      {shown.length > 0 && (
        <ul className="max-h-60 overflow-y-auto rounded-xl border border-line" role="listbox">
          {shown.slice(0, 8).map((c) => (
            <li key={c.code}>
              <button
                type="button"
                role="option"
                aria-selected={false}
                className="flex min-h-11 w-full items-center gap-2 px-3 text-start hover:bg-brand-50"
                onClick={() => {
                  onPick(c);
                  setQ("");
                  setResults([]);
                }}
                data-testid="icd-option"
              >
                <span className="font-mono text-sm" dir="ltr">
                  {c.code}
                </span>
                <span>{c.label_ar}</span>
                <span className="text-sm text-ink-muted" dir="ltr">
                  {c.label_en}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
