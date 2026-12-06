import { useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { errMsg } from "@/lib/api";

export const PinDialog = ({ open, onOpenChange, title, description, confirmLabel, onSubmit, testid }) => {
  const [pin, setPin] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await onSubmit(pin);
      setPin("");
      onOpenChange(false);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => { setError(null); setPin(""); onOpenChange(v); }}>
      <DialogContent className="max-w-sm rounded-2xl border-border bg-card" data-testid={`${testid}-dialog`}>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <Input
            type="password"
            inputMode="numeric"
            autoComplete="off"
            maxLength={4}
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 4))}
            placeholder="••••"
            className="tnum h-14 bg-secondary text-center text-2xl tracking-[0.6em]"
            data-testid={`${testid}-pin-input`}
            autoFocus
          />
          {error && <p className="text-sm text-[#FCA5A5]" data-testid={`${testid}-error`}>{error}</p>}
          <Button
            type="submit"
            disabled={pin.length !== 4 || busy}
            className="h-12 w-full text-base font-semibold"
            data-testid={`${testid}-confirm-btn`}
          >
            {busy ? "Checking…" : confirmLabel}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
};
