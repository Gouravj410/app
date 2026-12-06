import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CircleCheck, CircleAlert } from "lucide-react";
import { Switch } from "@/components/ui/switch";
import { useApi, errMsg } from "@/lib/api";

const ToggleRow = ({ label, desc, checked, onChange, disabled, testid }) => (
  <div className="flex items-center justify-between gap-4 py-3">
    <div>
      <p className="text-base font-semibold">{label}</p>
      <p className="text-sm text-muted-foreground">{desc}</p>
    </div>
    <Switch
      checked={checked}
      onCheckedChange={onChange}
      disabled={disabled}
      data-testid={testid}
      className="h-7 w-12 data-[state=checked]:bg-[#10B981] [&>span]:h-6 [&>span]:w-6 [&>span]:data-[state=checked]:translate-x-5"
    />
  </div>
);

export const ResponderControls = ({ responder }) => {
  const api = useApi();
  const qc = useQueryClient();
  const m = useMutation({
    mutationFn: (body) => api("put", "/responder/profile", body),
    onSuccess: (data) => qc.setQueryData(["me"], (old) => (old ? { ...old, responder: data } : old)),
    onError: (e) => toast.error(errMsg(e)),
  });
  const km = responder.config.radius_km;
  return (
    <section className="panel divide-y divide-border" data-testid="responder-controls">
      <ToggleRow
        label="Opt in as a responder"
        desc={`Let DURGA alert you when someone within ${km} km raises an SOS.`}
        checked={responder.opted_in}
        onChange={(v) => m.mutate({ opted_in: v })}
        disabled={m.isPending}
        testid="responder-optin-switch"
      />
      <ToggleRow
        label="Available now"
        desc="Switch off when you can't help — you won't be selected."
        checked={responder.available}
        onChange={(v) => m.mutate({ available: v })}
        disabled={m.isPending || !responder.opted_in}
        testid="responder-available-switch"
      />
    </section>
  );
};

export const Readiness = ({ responder }) => (
  <section
    data-testid="responder-readiness"
    className={`rounded-[10px] border p-4 ${
      responder.eligible ? "border-[#10B981]/40 bg-[#064E3B]/50" : "border-[#F59E0B]/40 bg-[#78350F]/40"
    }`}
  >
    <p className={`flex items-center gap-2 font-semibold ${responder.eligible ? "text-[#6EE7B7]" : "text-[#FCD34D]"}`}>
      {responder.eligible ? <CircleCheck className="h-5 w-5" /> : <CircleAlert className="h-5 w-5" />}
      <span data-testid="responder-eligibility-text">
        {responder.eligible ? "You can be selected for nearby SOS alerts" : "You will not receive SOS alerts yet"}
      </span>
    </p>
    {!responder.eligible && (
      <ul className="mt-2 list-disc space-y-1 pl-9 text-sm text-[#FDE68A]" data-testid="responder-readiness-reasons">
        {responder.reasons.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
    )}
  </section>
);
