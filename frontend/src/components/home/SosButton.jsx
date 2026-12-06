import { Loader2 } from "lucide-react";

export const SosButton = ({ countdown, sending, onStart, onAbort }) => {
  if (countdown !== null) {
    return (
      <div className="flex flex-col items-center gap-5">
        <button
          type="button"
          onClick={onAbort}
          data-testid="sos-countdown-btn"
          className="sos-ring grid h-[200px] w-[200px] place-items-center rounded-full bg-primary text-white"
        >
          <span className="text-center">
            <span className="tnum block text-6xl font-extrabold" data-testid="sos-countdown-value">{countdown}</span>
            <span className="block text-sm font-semibold">Sending SOS…</span>
          </span>
        </button>
        <button
          type="button"
          onClick={onAbort}
          data-testid="sos-abort-btn"
          className="h-12 rounded-full border border-border px-8 text-base font-semibold hover:bg-secondary"
        >
          Stop — don't send
        </button>
      </div>
    );
  }
  return (
    <button
      type="button"
      onClick={onStart}
      disabled={sending}
      data-testid="sos-trigger-btn"
      className="sos-ring grid h-[200px] w-[200px] place-items-center rounded-full bg-primary text-white transition-transform active:scale-95 disabled:opacity-80"
    >
      {sending ? (
        <span className="flex flex-col items-center gap-2 text-sm font-semibold">
          <Loader2 className="h-8 w-8 animate-spin" /> Alerting responders…
        </span>
      ) : (
        <span className="text-center">
          <span className="block text-5xl font-extrabold tracking-wider">SOS</span>
          <span className="block text-sm font-semibold opacity-90">Tap for help</span>
        </span>
      )}
    </button>
  );
};
