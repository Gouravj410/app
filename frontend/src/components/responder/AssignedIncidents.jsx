import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, Siren } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/StatusBadge";
import { useApi, errMsg } from "@/lib/api";
import { fmtDistance, timeAgo } from "@/lib/format";

const AssignedCard = ({ item, onAck, acking }) => {
  const { incident, my_recipient: rec } = item;
  const acked = rec.status === "ACKNOWLEDGED";
  return (
    <article className="rounded-2xl border border-primary/50 bg-gradient-to-b from-[#1F1430] to-[#190F28] p-4 shadow-[0_18px_40px_-30px_rgba(220,38,38,0.7)]" data-testid={`assigned-incident-${incident.id}`}>
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2 font-semibold">
          <Siren className="h-5 w-5 text-primary" /> SOS from {incident.originator_name}
        </span>
        <StatusBadge status={incident.status} testid={`assigned-status-${incident.id}`} />
      </div>
      <p className="tnum mt-2 text-sm text-muted-foreground">
        {fmtDistance(rec.distance_m)} away · raised {timeAgo(incident.created_at)} · {incident.code}
      </p>
      <div className="mt-4 grid grid-cols-2 gap-3">
        {acked ? (
          <span className="flex h-12 items-center justify-center gap-2 rounded-xl bg-[#064E3B] font-semibold text-[#6EE7B7]" data-testid={`assigned-acked-${incident.id}`}>
            <Check className="h-5 w-5" /> You're responding
          </span>
        ) : (
          <Button
            onClick={() => onAck(incident.id)}
            disabled={acking}
            className="h-12 rounded-xl bg-gradient-to-b from-[#34D399] to-[#10B981] font-semibold text-[#04261C] hover:from-[#6EE7B7] hover:to-[#34D399]"
            data-testid={`assigned-ack-btn-${incident.id}`}
          >
            Acknowledge
          </Button>
        )}
        <Button asChild variant="secondary" className="h-12 rounded-xl font-semibold">
          <Link to={`/incident/${incident.id}`} data-testid={`assigned-view-btn-${incident.id}`}>View & navigate</Link>
        </Button>
      </div>
    </article>
  );
};

export const AssignedIncidents = () => {
  const api = useApi();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["assigned"], queryFn: () => api("get", "/incidents/assigned"), refetchInterval: 5000 });
  const ack = useMutation({
    mutationFn: (id) => api("post", `/incidents/${id}/acknowledge`),
    onSuccess: () => {
      toast.success("Acknowledged — the person in distress can see you're coming");
      qc.invalidateQueries({ queryKey: ["assigned"] });
    },
    onError: (e) => toast.error(errMsg(e)),
  });
  const items = q.data || [];
  return (
    <section className="space-y-3" data-testid="assigned-incidents">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold md:text-lg">Incoming SOS alerts</h2>
        <span className="text-xs text-muted-foreground">Refreshes every 5 s</span>
      </div>
      {items.length === 0 ? (
        <p className="panel text-sm text-muted-foreground" data-testid="assigned-empty">
          {q.isLoading ? "Checking for alerts…" : "No active SOS alerts for you right now."}
        </p>
      ) : (
        items.map((item) => <AssignedCard key={item.incident.id} item={item} onAck={ack.mutate} acking={ack.isPending} />)
      )}
    </section>
  );
};
