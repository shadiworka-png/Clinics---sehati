"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, Tabs, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type {
  AccessLogRow,
  AttachmentRow,
  Consent,
  ConsentRequestRow,
  FacilityBrief,
  MyRecord,
  Page,
  Patient,
} from "@/lib/types";
import { PatientLabs } from "@/components/labs/PatientLabs";
import { PatientPrescriptions } from "@/components/pharmacy/PatientPrescriptions";
import { AttachmentList } from "./AttachmentList";
import { ProfileSummary } from "./ProfileSummary";
import { VisitCard } from "./VisitCard";

type Tab = "record" | "labs" | "rx" | "files" | "consents" | "requests" | "log";

function errorText(e: unknown, fallback: string): string {
  return (e instanceof ApiError && e.firstMessage) || fallback;
}

function GrantForm({ query, onDone }: { query: string; onDone: () => void }) {
  const t = useTranslations("record");
  const tc = useTranslations("common");
  const [q, setQ] = useState("");
  const [found, setFound] = useState<FacilityBrief[]>([]);
  const [facility, setFacility] = useState<FacilityBrief | null>(null);
  const [duration, setDuration] = useState<"until_revoked" | "visit">("until_revoked");
  const [error, setError] = useState<string | null>(null);

  async function search(e: FormEvent) {
    e.preventDefault();
    const page = await api<Page<FacilityBrief>>(`search/facilities?q=${encodeURIComponent(q)}`);
    setFound(page.results.filter((f) => f.kind === "clinic"));
  }

  async function grant() {
    if (!facility) return;
    try {
      const patient = new URLSearchParams(query).get("patient");
      await api("me/consents", {
        method: "POST",
        json: { facility: facility.id, duration, ...(patient ? { patient: Number(patient) } : {}) },
      });
      setFacility(null);
      setFound([]);
      setQ("");
      onDone();
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-bold">{t("grantTitle")}</h2>
      <form onSubmit={search} className="flex flex-wrap items-end gap-2">
        <div className="grow">
          <TextField label={t("facilitySearch")} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Button type="submit" variant="secondary">
          {tc("search")}
        </Button>
      </form>
      <ul className="space-y-1">
        {found.map((f) => (
          <li key={f.id}>
            <label className="flex min-h-11 items-center gap-2">
              <input
                type="radio"
                name="facility"
                checked={facility?.id === f.id}
                onChange={() => setFacility(f)}
              />
              {f.name} · {f.district_name}
            </label>
          </li>
        ))}
      </ul>
      {facility && (
        <>
          <SelectField
            label={t("grant")}
            value={duration}
            onChange={(e) => setDuration(e.target.value as "until_revoked" | "visit")}
          >
            <option value="until_revoked">{t("durationUntilRevoked")}</option>
            <option value="visit">{t("durationVisit")}</option>
          </SelectField>
          <Button onClick={grant}>{t("grant")}</Button>
        </>
      )}
      {error && <Alert tone="error">{error}</Alert>}
    </Card>
  );
}

/** "سجلي الطبي": the whole record, files, consents, requests and the access log. */
export function PatientRecord() {
  const t = useTranslations("record");
  const tc = useTranslations("common");
  const [tab, setTab] = useState<Tab>("record");
  const [who, setWho] = useState<string>("");
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const family = useApi<Patient[]>("me/dependents");
  const query = who ? `?patient=${who}` : "";
  const record = useApi<MyRecord>(tab === "record" ? `me/record${query}` : null);
  const files = useApi<AttachmentRow[]>(tab === "files" ? `me/record/attachments${query}` : null);
  const consents = useApi<Consent[]>(tab === "consents" ? `me/consents${query}` : null);
  const requests = useApi<ConsentRequestRow[]>(
    tab === "requests" ? `me/consent-requests${query}` : null,
  );
  const log = useApi<Page<AccessLogRow>>(tab === "log" ? `me/record/access-log${query}` : null);

  async function act(path: string, done: string, reload: () => Promise<void>) {
    try {
      await api(path, { method: "POST", json: { method: "web" } });
      setMessage({ tone: "info", text: done });
      await reload();
    } catch (e) {
      setMessage({ tone: "error", text: errorText(e, tc("error")) });
    }
  }

  const tabs: { id: Tab; label: string }[] = (
    ["record", "labs", "rx", "files", "consents", "requests", "log"] as const
  ).map((id) => ({ id, label: t(`tabs.${id}`) }));
  const notFound = record.error instanceof ApiError && record.error.status === 404;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      {(family.data?.length ?? 0) > 0 && (
        <div className="max-w-xs">
          <SelectField label={t("whose")} value={who} onChange={(e) => setWho(e.target.value)}>
            <option value="">{t("self")}</option>
            {family.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name}
              </option>
            ))}
          </SelectField>
        </div>
      )}
      <Tabs
        tabs={tabs}
        active={tab}
        onChange={(id) => {
          setTab(id);
          setMessage(null);
        }}
      />
      {message && <Alert tone={message.tone}>{message.text}</Alert>}

      {tab === "record" && (
        <div className="space-y-4">
          {notFound && <Alert tone="warn">{tc("error")}</Alert>}
          {record.loading && <p className="text-ink-muted">{tc("loading")}</p>}
          {record.data && (
            <>
              <h2 className="text-xl font-bold">{t("profile")}</h2>
              <ProfileSummary profile={record.data.profile} />
              <h2 className="text-xl font-bold">{t("visits")}</h2>
              {record.data.visits.length === 0 && <p className="text-ink-muted">{t("noVisits")}</p>}
              {record.data.visits.map((v) => (
                <VisitCard key={v.id} visit={v} />
              ))}
            </>
          )}
        </div>
      )}

      {tab === "labs" && <PatientLabs key={query} query={query} />}
      {tab === "rx" && <PatientPrescriptions key={query} query={query} />}

      {tab === "files" && files.data && (
        <AttachmentList
          rows={files.data}
          downloadBase="/api/backend/me/record/attachments"
          uploadPath={`me/record/attachments${query}`}
          onUploaded={() => void files.reload()}
        />
      )}

      {tab === "consents" && (
        <div className="space-y-3">
          <Alert>{t("consentsIntro")}</Alert>
          {consents.data?.filter((c) => c.active).length === 0 && (
            <p className="text-ink-muted">{t("noConsents")}</p>
          )}
          <ul className="space-y-2">
            {consents.data?.map((c) => (
              <li key={c.id}>
                <Card
                  className="flex flex-wrap items-center justify-between gap-2"
                  data-testid="consent-row"
                >
                  <div>
                    <p className="font-medium">
                      {c.doctor
                        ? t("consentDoctor", {
                            doctor: c.doctor.full_name,
                            facility: c.facility.name,
                          })
                        : t("consentFacility", { facility: c.facility.name })}
                    </p>
                    <p className="text-sm text-ink-muted">
                      {formatDate(c.starts_at)} · {t(`method.${c.method}`)} ·{" "}
                      {!c.active
                        ? t("revoked")
                        : c.ends_at
                          ? t("until", { date: formatDate(c.ends_at) })
                          : t("untilRevoked")}
                    </p>
                  </div>
                  {c.active && (
                    <Button
                      variant="secondary"
                      className="text-danger"
                      onClick={() =>
                        act(`me/consents/${c.id}/revoke`, t("revokedDone"), consents.reload)
                      }
                    >
                      {t("revoke")}
                    </Button>
                  )}
                </Card>
              </li>
            ))}
          </ul>
          <GrantForm query={query} onDone={() => void consents.reload()} />
        </div>
      )}

      {tab === "requests" && (
        <div className="space-y-2">
          {requests.data?.length === 0 && <p className="text-ink-muted">{t("noRequests")}</p>}
          {requests.data?.map((r) => (
            <Card key={r.id} className="space-y-2" data-testid="consent-request">
              <p>
                {t("requestFrom", {
                  doctor: r.doctor?.full_name ?? "",
                  facility: r.facility.name,
                  patient: r.patient.full_name,
                })}
              </p>
              <div className="flex gap-2">
                <Button
                  onClick={() =>
                    act(`me/consent-requests/${r.id}/accept`, t("accepted"), requests.reload)
                  }
                >
                  {t("accept")}
                </Button>
                <Button
                  variant="secondary"
                  onClick={() =>
                    act(`me/consent-requests/${r.id}/decline`, t("declined"), requests.reload)
                  }
                >
                  {t("decline")}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === "log" && (
        <div className="space-y-2">
          {log.data?.results.length === 0 && <p className="text-ink-muted">{t("noLog")}</p>}
          <ul className="space-y-2">
            {log.data?.results.map((row) => (
              <li key={row.id}>
                <Card
                  className={row.emergency ? "border-red-200 bg-red-50" : ""}
                  data-testid="log-row"
                >
                  <p className="font-medium">
                    {row.who} · {row.label}
                    {row.emergency && (
                      <span className="ms-2 text-danger">{t("emergencyMark")}</span>
                    )}
                    {row.by_sms_code && <span className="ms-2 text-ink-muted">{t("smsMark")}</span>}
                  </p>
                  <p className="text-sm text-ink-muted">
                    {new Date(row.at).toLocaleString("ar-YE", {
                      timeZone: "Asia/Aden",
                      numberingSystem: "latn",
                    })}
                    {row.facility ? ` · ${row.facility}` : null}
                  </p>
                </Card>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
