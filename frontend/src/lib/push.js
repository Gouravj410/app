export function getDeviceId() {
  let id = localStorage.getItem("durga_device_id");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("durga_device_id", id);
  }
  return id;
}

export const pushSupported = () =>
  "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

export const inIframe = () => {
  try {
    return window.self !== window.top;
  } catch {
    return true;
  }
};

function urlB64ToUint8Array(b64) {
  const padded = (b64 + "=".repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(padded);
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)));
}

export async function subscribeWebPush(vapidPublicKey) {
  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    throw new Error(
      permission === "denied"
        ? "Notifications are blocked for this site. Allow them in your browser settings."
        : "Notification permission was not granted.",
    );
  }
  const reg = await navigator.serviceWorker.register("/sw.js");
  await navigator.serviceWorker.ready;
  let sub = await reg.pushManager.getSubscription();
  if (!sub) {
    sub = await reg.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlB64ToUint8Array(vapidPublicKey),
    });
  }
  return JSON.stringify(sub.toJSON());
}
