import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

/** Icon next to text, per the spec's accessibility rule (icons never stand alone). */
export function IconLabel({ icon, children }: { icon: IconName; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-2">
      <Icon name={icon} className="shrink-0 text-brand-600" />
      <span>{children}</span>
    </span>
  );
}
