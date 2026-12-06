import { useCallback, useEffect, useState } from "react";

const ERRORS = {
  1: ["denied", "Location permission was denied. Allow location for this site in your browser settings."],
  2: ["unavailable", "Your position is unavailable. Check that GPS / location services are switched on."],
  3: ["timeout", "Getting your location took too long. Try again, ideally near a window or outdoors."],
};

export function useGeolocation() {
  const [state, setState] = useState({ status: "idle", fix: null, error: null });
  const [permission, setPermission] = useState("unknown");

  useEffect(() => {
    let status;
    navigator.permissions
      ?.query({ name: "geolocation" })
      .then((p) => {
        status = p;
        setPermission(p.state);
        p.onchange = () => setPermission(p.state);
      })
      .catch(() => {});
    return () => {
      if (status) status.onchange = null;
    };
  }, []);

  const locate = useCallback(
    () =>
      new Promise((resolve, reject) => {
        if (!("geolocation" in navigator)) {
          const message = "This browser cannot provide a location.";
          setState({ status: "unsupported", fix: null, error: message });
          reject({ code: "unsupported", message });
          return;
        }
        setState((s) => ({ ...s, status: "locating", error: null }));
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            const fix = {
              lat: pos.coords.latitude,
              lng: pos.coords.longitude,
              accuracy: pos.coords.accuracy,
              captured_at: new Date(pos.timestamp).toISOString(),
            };
            setState({ status: "ready", fix, error: null });
            resolve(fix);
          },
          (err) => {
            const [status, message] = ERRORS[err.code] || ["unavailable", err.message];
            setState({ status, fix: null, error: message });
            reject({ code: status, message });
          },
          { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 },
        );
      }),
    [],
  );

  return { ...state, permission, locate };
}
