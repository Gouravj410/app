import { ShieldAlert } from "lucide-react";

export const Brand = ({ compact = false }) => (
  <div className="flex items-center gap-2.5" data-testid="brand-mark">
    <span className="grid h-9 w-9 place-items-center rounded-[10px] bg-primary text-white">
      <ShieldAlert className="h-5 w-5" strokeWidth={2.4} />
    </span>
    <span className="leading-tight">
      <span className="block text-base font-extrabold tracking-[0.18em]">DURGA</span>
      {!compact && <span className="block text-xs text-muted-foreground">Emergency Response Network</span>}
    </span>
  </div>
);
