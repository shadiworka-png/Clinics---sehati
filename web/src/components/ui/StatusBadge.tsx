import { Icon } from "./Icon";

type Tone = "ok" | "warn" | "danger";

const tones: Record<Tone, string> = {
  ok: "bg-green-50 text-ok border-green-200",
  warn: "bg-amber-50 text-warn border-amber-200",
  danger: "bg-red-50 text-danger border-red-200",
};

const icons = { ok: "check", warn: "alert", danger: "offline" } as const;

export function StatusBadge({ tone, label }: { tone: Tone; label: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm font-medium ${tones[tone]}`}
    >
      <Icon name={icons[tone]} size={16} />
      {label}
    </span>
  );
}
