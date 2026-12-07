import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useOutletContext } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Phone, TriangleAlert } from "lucide-react";
import { useApi, errMsg } from "@/lib/api";
import { useGeolocation } from "@/hooks/useGeolocation";
import { fmtDistance, timeAgo } from "@/lib/format";
import { StatusBadge } from "@/components/StatusBadge";
import { SosButton } from "@/components/home/SosButton";
import { LocationStatus } from "@/components/home/LocationStatus";
import { NearbyPreview } from "@/components/home/NearbyPreview";

const ActiveIncidentCard = ({ view }) => {
  const { incident, recipients } = view;
  const acked = recipients.filter((r) => r.status === "ACKNOWLEDGED");
  return (
    <Link
      to={`/incident/${incident.id}`}
      data-testid="active-incident-card"
      className="block rounded-2xl border border-primary/60 bg-gradient-to-b from-[#2A0F1A] to-[#210B14] p-5 shadow-[0_18px_40px_-28px_rgba(220,38,38,0.8)] transition-colors hover:from-[#33121F] hover:to-[#2A0F1A]"
    >
      <div className="flex items-center justify-between">
        <span className="label-caps text-[#FCA5A5]">Your SOS is active</span>
        <StatusBadge status={incident.status} testid="active-incident-status" />
      </div>
      <p className="mt-3 text-lg font-semibold">
        {acked.length
          ? `${acked[0].responder_name} is responding (${fmtDistance(acked[0].distance_m)} away)`
          : recipients.length
            ? `${recipients.length} responder(s) alerted — waiting for acknowledgement`
            : "No eligible responder found nearby yet"}
      </p>
      <p className="mt-1 flex items-center justify-between text-sm text-muted-foreground">
        Raised {timeAgo(incident.created_at)} · {incident.code}
        <ChevronRight className="h-5 w-5" />
      </p>
    </Link>
  );
};

export default function Home() {
  const { me } = useOutletContext();
  const api = useApi();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const geo = useGeolocation();
  const fixPromise = useRef(null);
  const [countdown, setCountdown] = useState(null);
  const [sending, setSending] = useState(false);
  const [sosError, setSosError] = useState(null);
  const active = useQuery({
    queryKey: ["incident-active"],
    queryFn: () => api("get", "/incidents/active"),
    refetchInterval: 5000,
  });

  const sendSos = useCallback(async () => {
    setCountdown(null);
    setSending(true);
    try {
      const fix = await fixPromise.current;
      const res = await api("post", "/incidents", fix);
      qc.invalidateQueries({ queryKey: ["incident-active"] });
      navigate(`/incident/${res.incident.id}`);
    } catch (e) {
      setSosError(e?.response ? errMsg(e) : e?.message || "Could not send the SOS.");
    } finally {
      setSending(false);
    }
  }, [api, navigate, qc]);

  useEffect(() => {
    if (countdown === null) return;
    if (countdown === 0) {
      sendSos();
      return;
    }
    const t = setTimeout(() => setCountdown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [countdown, sendSos]);

  const start = () => {
    setSosError(null);
    fixPromise.current = geo.locate();
    fixPromise.current.catch(() => {});
    setCountdown(3);
  };

  const view = active.data?.incident;
  return (
    <div className="space-y-6" data-testid="home-page">
      <div className="space-y-2">
        <p className="label-caps">Hi {me.name?.split(" ")[0]}</p>
        <h1 className="text-4xl font-bold sm:text-5xl">Need help?</h1>
        <p className="text-base text-muted-foreground">
          Tap SOS. After a 3-second countdown, your live GPS position goes to the nearest available DURGA responders.
        </p>
      </div>

      {view ? (
        <ActiveIncidentCard view={view} />
      ) : (
        <div className="flex flex-col items-center gap-4 py-6">
          <SosButton countdown={countdown} sending={sending} onStart={start} onAbort={() => setCountdown(null)} />
          {countdown === null && !sending && (
            <p className="text-sm text-muted-foreground">Hold tight — you can stop the countdown anytime.</p>
          )}
        </div>
      )}

      {sosError && (
        <div className="flex items-start gap-3 rounded-2xl border border-primary/50 bg-[#450A0A] p-4 text-sm text-[#FCA5A5]" data-testid="sos-error">
          <TriangleAlert className="mt-0.5 h-5 w-5 shrink-0" />
          <span>SOS not sent: {sosError} If you are in danger, call 112 now.</span>
        </div>
      )}

      <a
        href="tel:112"
        data-testid="call-112-btn"
        className="flex h-14 items-center justify-center gap-2 rounded-2xl border border-border bg-secondary/70 text-base font-semibold transition-colors hover:bg-accent"
      >
        <Phone className="h-5 w-5 text-primary" /> Call 112 (national emergency)
      </a>

      <LocationStatus geo={geo} />
      <NearbyPreview fix={geo.fix} />
    </div>
  );
}
