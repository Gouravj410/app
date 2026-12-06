import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useApi } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { StatusBadge } from "@/components/StatusBadge";

export default function History() {
  const api = useApi();
  const q = useQuery({ queryKey: ["history"], queryFn: () => api("get", "/incidents/history"), refetchInterval: 15000 });
  const items = q.data || [];
  return (
    <div className="space-y-5" data-testid="history-page">
      <div className="space-y-2">
        <p className="label-caps">Incident history</p>
        <h1 className="text-3xl font-bold sm:text-4xl">Your incidents</h1>
        <p className="text-base text-muted-foreground">SOS alerts you raised and alerts you were selected for.</p>
      </div>
      {items.length === 0 ? (
        <p className="panel text-sm text-muted-foreground" data-testid="history-empty">
          {q.isLoading ? "Loading…" : "No incidents yet."}
        </p>
      ) : (
        <ul className="space-y-3">
          {items.map((i) => (
            <li key={i.id}>
              <Link
                to={`/incident/${i.id}`}
                className="panel flex items-center justify-between gap-3 transition-colors hover:bg-secondary"
                data-testid={`history-item-${i.id}`}
              >
                <div className="space-y-1">
                  <p className="font-semibold">
                    {i.role === "originator" ? "Raised by you" : `You were alerted · SOS from ${i.originator_name}`}
                  </p>
                  <p className="tnum text-sm text-muted-foreground">
                    {fmtDateTime(i.created_at)} · {i.code} · {i.selected} alerted, {i.acknowledged} responded
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={i.status} testid={`history-status-${i.id}`} />
                  <ChevronRight className="h-5 w-5 text-muted-foreground" />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
