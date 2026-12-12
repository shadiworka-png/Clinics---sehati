"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { TextField } from "@/components/ui";
import { api } from "@/lib/client";
import type { Drug, Page } from "@/lib/types";

/** Name, form and strength; the strength ("500 mg") is isolated left-to-right inside Arabic. */
export function drugLabel(drug: Drug): string {
  const strength = drug.strength ? `\u2066${drug.strength}\u2069` : "";
  return [drug.name_ar, drug.form, strength].filter(Boolean).join(" · ");
}

/** Search the drug catalog by Arabic, generic or trade name or code (typo tolerant). */
export function DrugPicker({
  onPick,
  exclude,
}: {
  onPick: (drug: Drug) => void;
  exclude: number[];
}) {
  const t = useTranslations("rx");
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Drug[]>([]);

  useEffect(() => {
    const query = q.trim();
    if (query.length < 2) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      api<Page<Drug>>(`drugs?q=${encodeURIComponent(query)}`)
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
      <TextField
        label={t("search")}
        value={q}
        onChange={(e) => setQ(e.target.value)}
        data-testid="drug-search"
      />
      {shown.length > 0 && (
        <ul className="max-h-60 overflow-y-auto rounded-xl border border-line" role="listbox">
          {shown.slice(0, 8).map((drug) => (
            <li key={drug.id}>
              <button
                type="button"
                role="option"
                aria-selected={false}
                className="flex min-h-11 w-full flex-wrap items-center gap-x-2 px-3 py-1 text-start hover:bg-brand-50"
                onClick={() => {
                  onPick(drug);
                  setQ("");
                  setResults([]);
                }}
                data-testid="drug-option"
              >
                <span>{drugLabel(drug)}</span>
                <span className="text-sm text-ink-muted" dir="ltr">
                  {drug.generic_name}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
