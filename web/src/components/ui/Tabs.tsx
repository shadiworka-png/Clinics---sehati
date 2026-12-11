"use client";

export function Tabs<T extends string>({
  tabs,
  active,
  onChange,
}: {
  tabs: { id: T; label: string }[];
  active: T;
  onChange: (id: T) => void;
}) {
  return (
    <div role="tablist" className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          role="tab"
          type="button"
          aria-selected={active === tab.id}
          onClick={() => onChange(tab.id)}
          className={`min-h-12 whitespace-nowrap px-4 font-medium ${
            active === tab.id ? "border-b-2 border-brand-600 text-brand-700" : "text-ink-muted"
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
