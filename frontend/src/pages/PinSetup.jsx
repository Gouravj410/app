import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { useApi, errMsg } from "@/lib/api";
import { Brand } from "@/components/Brand";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const PinField = ({ value, onChange, testid, label }) => (
  <label className="block space-y-2">
    <span className="label-caps">{label}</span>
    <Input
      type="password"
      inputMode="numeric"
      autoComplete="off"
      maxLength={4}
      value={value}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 4))}
      placeholder="••••"
      className="tnum h-14 bg-secondary text-center text-2xl tracking-[0.6em]"
      data-testid={testid}
    />
  </label>
);

export default function PinSetup({ me }) {
  const api = useApi();
  const qc = useQueryClient();
  const [pin, setPin] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (pin !== confirm) return setError("The two PINs do not match.");
    setBusy(true);
    setError(null);
    try {
      await api("post", "/me/pin", { pin });
      await qc.invalidateQueries({ queryKey: ["me"] });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-screen max-w-[440px] flex-col justify-center gap-8 px-5 py-10" data-testid="pin-setup-page">
      <Brand />
      <div className="panel space-y-5">
        <div className="space-y-3">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-primary/15 text-primary">
            <KeyRound className="h-6 w-6" />
          </span>
          <h1 className="text-3xl font-bold">Set your cancellation PIN</h1>
          <p className="text-base text-muted-foreground">
            Welcome, {me.name}. This 4-digit PIN is required to cancel or close an SOS you raise, so nobody else can
            silence your alert. It is stored only as a secure hash.
          </p>
        </div>
        <form onSubmit={submit} className="space-y-5">
          <PinField label="New PIN" value={pin} onChange={setPin} testid="pin-setup-input" />
          <PinField label="Confirm PIN" value={confirm} onChange={setConfirm} testid="pin-setup-confirm-input" />
          {error && <p className="text-sm text-[#FCA5A5]" data-testid="pin-setup-error">{error}</p>}
          <Button
            type="submit"
            disabled={pin.length !== 4 || confirm.length !== 4 || busy}
            className="h-12 w-full text-base font-semibold"
            data-testid="pin-setup-submit-btn"
          >
            {busy ? "Saving…" : "Save PIN and continue"}
          </Button>
        </form>
      </div>
    </div>
  );
}
