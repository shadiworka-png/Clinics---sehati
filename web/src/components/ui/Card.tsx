import type { HTMLAttributes } from "react";

export function Card({ className = "", ...rest }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={`rounded-[var(--radius-card)] border border-line bg-surface p-4 shadow-sm sm:p-5 ${className}`}
      {...rest}
    />
  );
}
