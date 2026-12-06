import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Loader2 } from "lucide-react";
import { useApi, errMsg } from "@/lib/api";
import { fmtDateTime, fmtDistance, isActive } from "@/lib/format";
import { StatusBadge } from "@/components/StatusBadge";
import { StatusStepper } from "@/components/incident/StatusStepper";
import { IncidentLocation } from "@/components/incident/IncidentLocation";
import { Recipients } from "@/components/incident/Recipients";
import { NoResponders } from "@/components/incident/NoResponders";
import { Timeline } from "@/components/incident/Timeline";
import { OriginatorActions, ResponderActions } from "@/components/incident/IncidentActions";

export default function IncidentPage() {
  const { id } = useParams();
  const api = useApi();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const q = useQuery({
    queryKey: ["incident", id],
    queryFn: () => api("get", `/incidents/${id}`),
    refetchInterval: (query) => (isActive(query.state.data?.incident?.status) ? 5000 : false),
  });

  // PIN dialogs need errors thrown back to them; plain buttons get a toast.
  const act = async (action, body, { toastErrors = !body?.pin } = {}) => {
    setBusy(true);
    try {
      const data = await api("post", `/incidents/${id}/${action}`, body);
      qc.setQueryData(["incident", id], data);
      qc.invalidateQueries({ queryKey: ["incident-active"] });
      qc.invalidateQueries({ queryKey: ["assigned"] });
    } catch (e) {
      if (!toastErrors) throw e;
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  if (q.isLoading) {
    return <p className="flex items-center gap-2 text-muted-foreground"><Loader2 className="h-4 w-4 animate-spin" /> Loading incident…</p>;
  }
  if (q.isError) return <p className="panel text-[#FCA5A5]" data-testid="incident-error">{errMsg(q.error)}</p>;

  const { incident, role, recipients, my_recipient: mine, attempts } = q.data;
  const active = isActive(incident.status);
  return (
    <div className="space-y-5" data-testid="incident-page">
      <Link to={role === "originator" ? "/" : "/responder"} className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-white" data-testid="incident-back-link">
        <ArrowLeft className="h-4 w-4" /> Back
      </Link>
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-3">
          <p className="label-caps">{role === "originator" ? "Your SOS" : `SOS from ${incident.originator_name}`} · {incident.code}</p>
          <StatusBadge status={incident.status} testid="incident-status-badge" />
        </div>
        <h1 className="text-3xl font-bold" data-testid="incident-headline">
          {incident.status === "ACKNOWLEDGED" && incident.acknowledged_by
            ? `${incident.acknowledged_by.responder_name} is on the way`
            : incident.status === "ALERTING"
              ? "Alerting nearby responders"
              : incident.status === "CREATED"
                ? "SOS recorded"
                : incident.status === "RESOLVED"
                  ? "Resolved"
                  : "Cancelled"}
        </h1>
        <p className="tnum text-sm text-muted-foreground">
          Raised {fmtDateTime(incident.created_at)}
          {role === "responder" && mine ? ` · ${fmtDistance(mine.distance_m)} from your last location` : ""}
        </p>
      </div>
      <StatusStepper status={incident.status} timeline={incident.timeline} />
      {role === "responder" && active && <ResponderActions mine={mine} status={incident.status} act={act} busy={busy} />}
      {role === "originator" && active && recipients.length === 0 && (
        <NoResponders incident={incident} onRetry={() => act("realert")} retrying={busy} />
      )}
      <IncidentLocation location={incident.location} showDirections={role === "responder"} />
      {recipients.length > 0 && <Recipients recipients={recipients} attempts={attempts} showAttempts={role === "originator"} />}
      {role === "originator" && active && <OriginatorActions act={act} />}
      <Timeline items={incident.timeline} />
    </div>
  );
}
