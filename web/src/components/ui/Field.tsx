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
