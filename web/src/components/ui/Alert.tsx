import type { ReactNode } from "react";
import { Icon } from "./Icon";

const tones = {
  info: "border-brand-100 bg-brand-50 text-brand-700",
  error: "border-red-200 bg-red-50 text-danger",
  warn: "border-amber-200 bg-amber-50 text-warn",
} as const;

export function Alert({
  tone = "info",
  children,
}: {
  tone?: keyof typeof tones;
  children: ReactNode;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`flex items-start gap-2 rounded-xl border px-3 py-2 ${tones[tone]}`}
    >
      <Icon name={tone === "info" ? "check" : "alert"} size={20} className="mt-1 shrink-0" />
      <div>{children}</div>
    </div>
  );
}
