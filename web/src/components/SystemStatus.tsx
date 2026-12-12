import { getTranslations } from "next-intl/server";
import { getHealth } from "@/lib/api";
import { Card, StatusBadge } from "./ui";

export async function SystemStatus() {
  const t = await getTranslations("status");
  const health = await getHealth();

  const badge = !health.reachable ? (
    <StatusBadge tone="danger" label={t("unreachable")} />
  ) : health.status === "ok" ? (
    <StatusBadge tone="ok" label={t("ok")} />
  ) : (
    <StatusBadge tone="warn" label={t("degraded")} />
  );

  return (
    <Card aria-labelledby="system-status-title" data-testid="system-status">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="system-status-title" className="text-lg font-bold">
          {t("title")}
        </h2>
        {badge}
      </div>
      {health.reachable && (
        <ul className="mt-3 space-y-1 text-ink-muted">
          {(["database", "cache", "scheduler", "backup"] as const)
            .filter((name) => name in health.checks)
            .map((name) => (
              <li key={name} className="flex justify-between">
                <span>{t(`checks.${name}`)}</span>
                <span>{t(`check.${health.checks[name] === "ok" ? "ok" : "fail"}`)}</span>
              </li>
            ))}
        </ul>
      )}
    </Card>
  );
}
