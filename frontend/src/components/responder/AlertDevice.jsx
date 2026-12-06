import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { BellOff, BellRing, Loader2, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useApi, errMsg } from "@/lib/api";
import { getDeviceId, inIframe, pushSupported, subscribeWebPush } from "@/lib/push";
import { timeAgo } from "@/lib/format";

const PermissionHint = ({ supported, permission }) => {
  if (!supported) return <p className="text-sm text-[#FCD34D]">This browser does not support web push notifications.</p>;
  if (permission === "denied")
    return <p className="text-sm text-[#FCA5A5]">Notifications are blocked for this site. Allow them in browser settings.</p>;
  if (inIframe() && permission !== "granted")
    return <p className="text-sm text-[#FCD34D]">Inside an embedded preview the browser may refuse permission — open DURGA in its own tab.</p>;
  return null;
};

export const AlertDevice = () => {
  const api = useApi();
  const qc = useQueryClient();
  const supported = pushSupported();
  const [permission, setPermission] = useState(supported ? Notification.permission : "unsupported");
  const [busy, setBusy] = useState(null);
  const cfg = useQuery({ queryKey: ["push-config"], queryFn: () => api("get", "/push/config") });
  const devices = useQuery({ queryKey: ["devices"], queryFn: () => api("get", "/devices") });
  const deviceId = getDeviceId();
  const mine = devices.data?.find((d) => d.platform === "web" && d.device_id === deviceId);
  const others = (devices.data || []).filter((d) => d !== mine && d.active);

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["devices"] });
    qc.invalidateQueries({ queryKey: ["me"] });
  };

  const run = async (kind, fn) => {
    setBusy(kind);
    try {
      await fn();
    } catch (e) {
      toast.error(e?.response ? errMsg(e) : e.message);
    } finally {
      setBusy(null);
      if (supported) setPermission(Notification.permission);
    }
  };

  const enable = () =>
    run("enable", async () => {
      const token = await subscribeWebPush(cfg.data.webpush.vapid_public_key);
      await api("post", "/devices", { device_id: deviceId, platform: "web", provider: "webpush", token, app_version: "web-0.1.0" });
      refresh();
      toast.success("Alerts enabled on this browser");
    });

  const test = () =>
    run("test", async () => {
      const res = await api("post", `/devices/${mine.id}/test`);
      if (res.status === "ACCEPTED") toast.success("Test push accepted by the push service — check your notifications");
      else toast.error(`Test push ${res.status}: ${res.error || ""}`);
      refresh();
    });

  const disable = () =>
    run("disable", async () => {
      await api("delete", `/devices/${mine.id}`);
      refresh();
      toast.success("Alerts disabled on this browser");
    });

  const active = mine?.active;
  return (
    <section className="panel space-y-4" data-testid="alert-device-card">
      <div className="flex items-center justify-between">
        <span className="label-caps">Alerts on this device</span>
        <span className="text-xs text-muted-foreground" data-testid="notification-permission-state">Permission: {permission}</span>
      </div>
      <p className="flex items-center gap-2 text-base font-semibold" data-testid="device-registration-status">
        {active ? <BellRing className="h-5 w-5 text-[#10B981]" /> : <BellOff className="h-5 w-5 text-muted-foreground" />}
        {active
          ? `Web push active · ${mine.token_hint}`
          : mine
            ? `Inactive: ${mine.deactivated_reason || "disabled"}`
            : "This browser is not registered for alerts"}
      </p>
      {active && <p className="text-xs text-muted-foreground">Registered {timeAgo(mine.updated_at)} · device {deviceId.slice(0, 8)}</p>}
      <PermissionHint supported={supported} permission={permission} />
      {cfg.data && !cfg.data.webpush.ready && (
        <p className="text-sm text-[#FCD34D]">Web push is not configured on the server.</p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Button
          onClick={enable}
          disabled={!supported || !cfg.data?.webpush.ready || busy !== null}
          variant={active ? "secondary" : "default"}
          className="h-12 font-semibold"
          data-testid="enable-alerts-btn"
        >
          {busy === "enable" && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          {active ? "Refresh registration" : "Enable alerts on this device"}
        </Button>
        {active && (
          <Button onClick={test} disabled={busy !== null} variant="secondary" className="h-12 font-semibold" data-testid="test-alert-btn">
            {busy === "test" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Send className="mr-2 h-4 w-4" />}
            Send test alert
          </Button>
        )}
      </div>
      {active && (
        <button type="button" onClick={disable} className="text-sm text-muted-foreground underline-offset-4 hover:underline" data-testid="disable-alerts-btn">
          Disable alerts on this browser
        </button>
      )}
      {others.length > 0 && (
        <p className="text-xs text-muted-foreground" data-testid="other-devices-count">
          {others.length} other active device(s): {others.map((d) => `${d.platform}/${d.provider}`).join(", ")}
        </p>
      )}
    </section>
  );
};
