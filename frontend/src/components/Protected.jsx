import { Navigate, Outlet } from "react-router-dom";
import { Show } from "@clerk/react";
import { useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { useApi, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import PinSetup from "@/pages/PinSetup";

export const FullLoader = ({ label = "Loading DURGA…" }) => (
  <div className="grid min-h-screen place-items-center text-muted-foreground" data-testid="full-loader">
    <div className="flex items-center gap-3">
      <Loader2 className="h-5 w-5 animate-spin" /> {label}
    </div>
  </div>
);

function ProfileGate() {
  const api = useApi();
  const me = useQuery({ queryKey: ["me"], queryFn: () => api("get", "/me"), staleTime: 5000 });
  if (me.isLoading) return <FullLoader />;
  if (me.isError) {
    return (
      <div className="grid min-h-screen place-items-center px-6 text-center" data-testid="profile-error">
        <div className="space-y-4">
          <p className="text-muted-foreground">Could not load your profile: {errMsg(me.error)}</p>
          <Button onClick={() => me.refetch()} data-testid="profile-retry-btn">Try again</Button>
        </div>
      </div>
    );
  }
  if (!me.data.has_pin) return <PinSetup me={me.data} />;
  return <Outlet context={{ me: me.data }} />;
}

export default function Protected() {
  return (
    <>
      <Show when="signed-in">
        <ProfileGate />
      </Show>
      <Show when="signed-out">
        <Navigate to="/sign-in" replace />
      </Show>
    </>
  );
}
