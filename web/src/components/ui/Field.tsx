import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";

const control =
  "mt-1 block w-full min-h-12 rounded-xl border border-line bg-surface px-3 text-base text-ink placeholder:text-ink-muted/70 focus:border-brand-500";

export function TextField({
  label,
  hint,
  error,
  ...rest
}: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string; error?: string }) {
  const id = useId();
  return (
    <label htmlFor={id} className="block">
      <span className="font-medium">{label}</span>
      <input
        id={id}
        className={control}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint ? `${id}-hint` : undefined}
        {...rest}
      />
      {hint && (
        <span id={`${id}-hint`} className="mt-1 block text-sm text-ink-muted">
          {hint}
        </span>
      )}
      {error && <span className="mt-1 block text-sm text-danger">{error}</span>}
    </label>
  );
}

export function SelectField({
  label,
  children,
  ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }) {
  const id = useId();
  return (
    <label htmlFor={id} className="block">
      <span className="font-medium">{label}</span>
      <select id={id} className={control} {...rest}>
        {children}
      </select>
    </label>
  );
}

/** Owner decision (2026-12-12): working hours move in quarter hours only. */
const MINUTES = [0, 15, 30, 45];
const pad = (n: number) => String(n).padStart(2, "0");

/**
 * A 12-hour time picker with plain Arabic periods (صباحاً / مساءً) instead of AM/PM.
 * Reads and writes "HH:MM" in 24-hour form, which is what the API stores.
 */
export function TimeField12({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (hhmm: string) => void;
}) {
  const id = useId();
  const [hText = "0", mText = "0"] = (value || "00:00").split(":");
  const h24 = Number.parseInt(hText, 10) || 0;
  const m = Number.parseInt(mText, 10) || 0;
  const evening = h24 >= 12;
  const hour12 = h24 % 12 === 0 ? 12 : h24 % 12;
  const minutes = MINUTES.includes(m) ? MINUTES : [...MINUTES, m].sort((a, b) => a - b);
  const emit = (hour: number, minute: number, pm: boolean) =>
    onChange(`${pad((hour % 12) + (pm ? 12 : 0))}:${pad(minute)}`);
  const small =
    "block min-h-12 rounded-xl border border-line bg-surface px-2 text-base text-ink focus:border-brand-500";
  return (
    <fieldset className="block">
      <legend id={id} className="font-medium">
        {label}
      </legend>
      <div className="mt-1 flex gap-1" dir="rtl">
        <select
          aria-label={`${label}: الساعة`}
          className={small}
          value={hour12}
          onChange={(e) => emit(Number(e.target.value), m, evening)}
        >
          {Array.from({ length: 12 }, (_, i) => i + 1).map((h) => (
            <option key={h} value={h}>
              {h}
            </option>
          ))}
        </select>
        <select
          aria-label={`${label}: الدقائق`}
          className={small}
          value={m}
          onChange={(e) => emit(hour12, Number(e.target.value), evening)}
        >
          {minutes.map((mm) => (
            <option key={mm} value={mm}>
              {pad(mm)}
            </option>
          ))}
        </select>
        <select
          aria-label={`${label}: الفترة`}
          className={small}
          value={evening ? "pm" : "am"}
          onChange={(e) => emit(hour12, m, e.target.value === "pm")}
        >
          <option value="am">صباحاً</option>
          <option value="pm">مساءً</option>
        </select>
      </div>
    </fieldset>
  );
}
