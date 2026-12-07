import { useState } from "react";
import { Check, CircleCheckBig, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PinDialog } from "@/components/PinDialog";

export const OriginatorActions = ({ act }) => {
  const [dialog, setDialog] = useState(null);
  return (
    <section className="grid gap-3 sm:grid-cols-2" data-testid="originator-actions">
      <Button variant="secondary" onClick={() => setDialog("resolve")} className="h-12 font-semibold" data-testid="originator-resolve-btn">
        <CircleCheckBig className="mr-2 h-5 w-5 text-[#10B981]" /> I'm safe — resolve
      </Button>
      <Button variant="outline" onClick={() => setDialog("cancel")} className="h-12 border-primary/60 bg-transparent font-semibold text-[#FCA5A5] hover:bg-[#450A0A]" data-testid="originator-cancel-btn">
        <XCircle className="mr-2 h-5 w-5" /> Cancel SOS
      </Button>
      <PinDialog
        open={dialog === "cancel"}
        onOpenChange={(v) => setDialog(v ? "cancel" : null)}
        title="Cancel this SOS?"
        description="Enter your 4-digit PIN. Responders will see the SOS was cancelled."
        confirmLabel="Cancel SOS"
        onSubmit={(pin) => act("cancel", { pin })}
        testid="cancel"
      />
      <PinDialog
        open={dialog === "resolve"}
        onOpenChange={(v) => setDialog(v ? "resolve" : null)}
        title="Mark as resolved?"
        description="Enter your 4-digit PIN to confirm you're safe."
        confirmLabel="Resolve"
        onSubmit={(pin) => act("resolve", { pin })}
        testid="resolve"
      />
    </section>
  );
};

export const ResponderActions = ({ mine, status, act, busy }) => {
  const acked = mine?.status === "ACKNOWLEDGED";
  if (!acked) {
    return (
      <Button
        onClick={() => act("acknowledge")}
        disabled={busy || !["ALERTING", "ACKNOWLEDGED"].includes(status)}
        className="h-16 w-full rounded-2xl bg-gradient-to-b from-[#34D399] to-[#10B981] text-lg font-bold text-[#04261C] shadow-[0_10px_30px_-10px_rgba(16,185,129,0.6)] transition-transform hover:from-[#6EE7B7] hover:to-[#34D399] active:scale-[0.99]"
        data-testid="responder-acknowledge-btn"
      >
        <Check className="mr-2 h-6 w-6" /> Acknowledge — I'm coming
      </Button>
    );
  }
  return (
    <section className="space-y-2" data-testid="responder-actions">
      <span className="flex h-14 items-center justify-center gap-2 rounded-2xl border border-[#10B981]/30 bg-[#064E3B] text-base font-semibold text-[#6EE7B7]" data-testid="responder-acked-badge">
        <Check className="h-5 w-5" /> You're responding — the person in distress can see you're coming
      </span>
      <p className="px-1 text-center text-xs text-muted-foreground" data-testid="responder-resolve-note">
        Only the person who raised this SOS can close it. Stay with them until they're safe.
      </p>
    </section>
  );
};
