import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Loader2, LocateFixed } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { useApi, errMsg } from "@/lib/api";
import { useGeolocation } from "@/hooks/useGeolocation";
import { useNow } from "@/hooks/useNow";
import { timeAgo } from "@/lib/format";

const AUTO_KEY = "durga_auto_location";

export const LocationShare = ({ responder }) => {
  const api = useApi();
  const qc = useQueryClient();
  const geo = useGeolocation();
  const { locate } = geo;
  useNow(15000);
  const [auto, setAuto] = useState(() => localStorage.getItem(AUTO_KEY) === "1");
  const loc = responder.location;

  const share = useCallback(
    async (silent = false) => {
      try {
        const fix = await locate();
        const data = await api("post", "/locations", fix);
        qc.setQueryData(["me"], (old) => (old ? { ...old, responder: data } : old));
        if (!silent) toast.success("Location shared");
      } catch (e) {
        toast.error(e?.response ? errMsg(e) : e.message);
      }
    },
    [api, locate, qc],
  );

  useEffect(() => {
    if (!auto || !responder.opted_in) return;
    const t = setInterval(() => share(true), 120000);
    return () => clearInterval(t);
  }, [auto, responder.opted_in, share]);

  const toggleAuto = (v) => {
    setAuto(!!v);
    localStorage.setItem(AUTO_KEY, v ? "1" : "0");
  };

  return (
    <section className="panel space-y-4" data-testid="location-share-card">
      <div className="flex items-center justify-between">
        <span className="label-caps">Responder location</span>
        {loc && (
          <span
            data-testid="location-freshness-badge"
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              responder.location_fresh ? "bg-[#064E3B] text-[#6EE7B7]" : "bg-[#78350F] text-[#FCD34D]"
            }`}
          >
            {responder.location_fresh ? "Fresh" : "Stale"}
          </span>
        )}
      </div>
      {loc ? (
        <div className="tnum text-sm" data-testid="responder-location-details">
          <p className="font-semibold">{loc.lat.toFixed(5)}, {loc.lng.toFixed(5)}</p>
          <p className="text-muted-foreground">
            ±{Math.round(loc.accuracy)} m · captured {timeAgo(loc.captured_at)} · valid for{" "}
            {responder.config.freshness_minutes} min
          </p>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No location shared yet. Location is only taken when you tap the button.</p>
      )}
      {geo.error && <p className="text-sm text-[#FCA5A5]" data-testid="responder-location-error">{geo.error}</p>}
      <Button
        onClick={() => share(false)}
        disabled={!responder.opted_in || geo.status === "locating"}
        className="h-12 w-full text-base font-semibold"
        data-testid="share-location-btn"
      >
        {geo.status === "locating" ? <Loader2 className="mr-2 h-5 w-5 animate-spin" /> : <LocateFixed className="mr-2 h-5 w-5" />}
        {geo.status === "locating" ? "Getting GPS fix…" : "Share my current location"}
      </Button>
      <label className="flex items-center gap-3 text-sm text-muted-foreground">
        <Checkbox checked={auto} onCheckedChange={toggleAuto} disabled={!responder.opted_in} data-testid="auto-location-checkbox" />
        Re-share every 2 minutes while this page is open (no background tracking)
      </label>
    </section>
  );
};
