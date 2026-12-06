import { Crosshair, Loader2, MapPinOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { fmtTime } from "@/lib/format";

const PERMISSION_LABEL = { granted: "Allowed", denied: "Blocked", prompt: "Will ask", unknown: "Unknown" };

export const LocationStatus = ({ geo }) => {
  const bad = ["denied", "unavailable", "timeout", "unsupported"].includes(geo.status);
  return (
    <section className="panel space-y-3" data-testid="location-status-card">
      <div className="flex items-center justify-between">
        <span className="label-caps">Your location</span>
        <span className="text-xs text-muted-foreground" data-testid="location-permission-state">
          Permission: {PERMISSION_LABEL[geo.permission] || geo.permission}
        </span>
      </div>
      {geo.fix ? (
        <div className="tnum text-sm" data-testid="location-fix">
          <p className="font-semibold">
            {geo.fix.lat.toFixed(5)}, {geo.fix.lng.toFixed(5)}
          </p>
          <p className="text-muted-foreground">
            Accurate to ±{Math.round(geo.fix.accuracy)} m · captured {fmtTime(geo.fix.captured_at)}
          </p>
        </div>
      ) : bad ? (
        <p className="flex items-start gap-2 text-sm text-[#FCA5A5]" data-testid="location-error">
          <MapPinOff className="mt-0.5 h-4 w-4 shrink-0" /> {geo.error}
        </p>
      ) : (
        <p className="text-sm text-muted-foreground">Your GPS position is captured fresh when you send an SOS.</p>
      )}
      <Button
        variant="secondary"
        onClick={() => geo.locate().catch(() => {})}
        disabled={geo.status === "locating"}
        className="h-12 w-full font-semibold"
        data-testid="check-location-btn"
      >
        {geo.status === "locating" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Crosshair className="mr-2 h-4 w-4" />}
        {geo.status === "locating" ? "Getting GPS fix…" : "Check my location"}
      </Button>
    </section>
  );
};
