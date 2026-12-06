import { Loader2, Phone, RefreshCw, UserX } from "lucide-react";
import { Button } from "@/components/ui/button";

export const NoResponders = ({ incident, onRetry, retrying }) => {
  const last = incident.dispatch_rounds?.[incident.dispatch_rounds.length - 1];
  const s = last?.stats;
  return (
    <section className="space-y-4 rounded-[10px] border border-[#F59E0B]/40 bg-[#78350F]/30 p-5" data-testid="no-responders-card">
      <p className="flex items-center gap-2 text-lg font-semibold text-[#FCD34D]">
        <UserX className="h-5 w-5" /> No eligible responder within {last?.radius_km ?? 1} km
      </p>
      {s && (
        <ul className="tnum space-y-1 text-sm text-[#FDE68A]" data-testid="no-responders-stats">
          <li>Opted-in & available: {s.available_responders}</li>
          <li>…with a location from the last few minutes: {s.with_fresh_location}</li>
          <li>…with an alert-capable device: {s.with_alert_device}</li>
          <li>…within range: {s.within_radius}</li>
        </ul>
      )}
      <p className="text-sm text-muted-foreground">Your SOS is recorded. Call 112 now and search again in a moment.</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <a href="tel:112" className="flex h-12 items-center justify-center gap-2 rounded-[10px] bg-primary font-semibold text-white" data-testid="no-responders-call-112">
          <Phone className="h-4 w-4" /> Call 112
        </a>
        <Button onClick={onRetry} disabled={retrying} variant="secondary" className="h-12 font-semibold" data-testid="realert-btn">
          {retrying ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />}
          Search again
        </Button>
      </div>
    </section>
  );
};
