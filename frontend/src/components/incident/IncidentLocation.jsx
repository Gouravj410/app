import { ExternalLink, Navigation } from "lucide-react";
import { fmtDateTime } from "@/lib/format";

export const IncidentLocation = ({ location, showDirections }) => {
  const q = `${location.lat},${location.lng}`;
  return (
    <section className="panel space-y-3" data-testid="incident-location-card">
      <span className="label-caps">SOS location</span>
      <div className="tnum">
        <p className="text-xl font-semibold" data-testid="incident-coordinates">
          {location.lat.toFixed(6)}, {location.lng.toFixed(6)}
        </p>
        <p className="text-sm text-muted-foreground">
          Accuracy ±{Math.round(location.accuracy)} m · captured {fmtDateTime(location.captured_at)}
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <a
          href={`https://www.google.com/maps?q=${q}`}
          target="_blank"
          rel="noreferrer"
          data-testid="incident-map-link"
          className="flex h-12 items-center justify-center gap-2 rounded-2xl bg-secondary font-semibold transition-colors hover:bg-accent"
        >
          <ExternalLink className="h-4 w-4" /> Open in Maps
        </a>
        {showDirections && (
          <a
            href={`https://www.google.com/maps/dir/?api=1&destination=${q}`}
            target="_blank"
            rel="noreferrer"
            data-testid="incident-directions-link"
            className="flex h-12 items-center justify-center gap-2 rounded-2xl bg-[#1E3A8A] font-semibold text-[#DBEAFE] transition-colors hover:bg-[#1D4ED8]"
          >
            <Navigation className="h-4 w-4" /> Directions
          </a>
        )}
      </div>
    </section>
  );
};
