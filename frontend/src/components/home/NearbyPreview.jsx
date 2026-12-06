import { useQuery } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { useApi } from "@/lib/api";
import { fmtDistance } from "@/lib/format";

export const NearbyPreview = ({ fix }) => {
  const api = useApi();
  const q = useQuery({
    queryKey: ["nearby", fix?.lat.toFixed(4), fix?.lng.toFixed(4)],
    queryFn: () => api("get", `/responders/nearby?lat=${fix.lat}&lng=${fix.lng}`),
    enabled: !!fix,
    refetchInterval: 30000,
  });
  if (!fix || !q.data) return null;
  const { count, responders, radius_km } = q.data;
  return (
    <section className="panel flex items-start gap-3" data-testid="nearby-preview-card">
      <Users className={`mt-0.5 h-5 w-5 shrink-0 ${count ? "text-[#10B981]" : "text-[#FCD34D]"}`} />
      <div className="text-sm">
        <p className="font-semibold" data-testid="nearby-count">
          {count
            ? `${count} eligible responder${count > 1 ? "s" : ""} within ${radius_km} km right now`
            : `No eligible responder within ${radius_km} km right now`}
        </p>
        <p className="tnum text-muted-foreground">
          {count
            ? `Nearest ${fmtDistance(responders[0].distance_m)} away.`
            : "Your SOS will still be recorded. Call 112 for official help."}
        </p>
      </div>
    </section>
  );
};
