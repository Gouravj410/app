import { useQuery } from "@tanstack/react-query";
import { useOutletContext } from "react-router-dom";
import { useApi } from "@/lib/api";
import { ResponderControls, Readiness } from "@/components/responder/ResponderControls";
import { LocationShare } from "@/components/responder/LocationShare";
import { AlertDevice } from "@/components/responder/AlertDevice";
import { AssignedIncidents } from "@/components/responder/AssignedIncidents";

export default function Responder() {
  const { me } = useOutletContext();
  const api = useApi();
  useQuery({ queryKey: ["me"], queryFn: () => api("get", "/me"), refetchInterval: 15000 });
  const responder = me.responder;
  return (
    <div className="space-y-5" data-testid="responder-page">
      <div className="space-y-2">
        <p className="label-caps">Responder dashboard</p>
        <h1 className="text-3xl font-bold sm:text-4xl">Be the help nearby</h1>
        <p className="text-base text-muted-foreground">
          You're selected only when you're opted in, available, shared a location in the last{" "}
          {responder.config.freshness_minutes} minutes and have an alert-capable device.
        </p>
      </div>
      <Readiness responder={responder} />
      <AssignedIncidents />
      <ResponderControls responder={responder} />
      <LocationShare responder={responder} />
      <AlertDevice />
    </div>
  );
}
