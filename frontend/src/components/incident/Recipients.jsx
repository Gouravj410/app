import { Check, Clock } from "lucide-react";
import { ATTEMPT_META, fmtDistance, fmtTime } from "@/lib/format";

const AttemptLine = ({ a }) => {
  const meta = ATTEMPT_META[a.status] || ATTEMPT_META.FAILED;
  return (
    <li className={`text-xs ${meta.cls}`} data-testid={`attempt-${a.id}`}>
      {a.platform}/{a.provider}: {meta.label}
      {a.http_status ? ` (HTTP ${a.http_status})` : ""} · {fmtTime(a.attempted_at)}
    </li>
  );
};

export const Recipients = ({ recipients, attempts, showAttempts }) => (
  <section className="panel space-y-3" data-testid="incident-recipients">
    <div className="flex items-center justify-between">
      <span className="label-caps">Selected responders</span>
      <span className="text-xs text-muted-foreground">{recipients.length} selected</span>
    </div>
    <ul className="divide-y divide-border">
      {recipients.map((r) => {
        const acked = r.status === "ACKNOWLEDGED";
        return (
          <li key={r.id} className="py-3" data-testid={`recipient-${r.id}`}>
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="font-semibold">{r.responder_name}</p>
                <p className="tnum text-sm text-muted-foreground">{fmtDistance(r.distance_m)} away</p>
              </div>
              <span
                data-testid={`recipient-status-${r.id}`}
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                  acked ? "bg-[#064E3B] text-[#6EE7B7]" : "bg-[#78350F] text-[#FCD34D]"
                }`}
              >
                {acked ? <Check className="h-3.5 w-3.5" /> : <Clock className="h-3.5 w-3.5" />}
                {acked ? `Responding · ${fmtTime(r.acknowledged_at)}` : "Alerted"}
              </span>
            </div>
            {showAttempts && (
              <ul className="mt-2 space-y-0.5">
                {attempts.filter((a) => a.recipient_id === r.id).map((a) => (
                  <AttemptLine key={a.id} a={a} />
                ))}
              </ul>
            )}
          </li>
        );
      })}
    </ul>
  </section>
);
