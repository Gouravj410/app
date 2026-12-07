const STEPS = ["CREATED", "ALERTING", "ACKNOWLEDGED", "RESOLVED"];

export const StatusStepper = ({ status, timeline }) => {
  const reached = new Set(timeline.map((t) => t.status).filter(Boolean));
  const cancelled = status === "CANCELLED";
  const steps = cancelled ? [...STEPS.filter((s) => reached.has(s)), "CANCELLED"] : STEPS;
  return (
    <ol className="grid gap-2" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }} data-testid="status-stepper">
      {steps.map((s) => {
        const done = reached.has(s) || s === status;
        const current = s === status;
        const color = s === "CANCELLED" ? "bg-[#EF4444]" : current ? "bg-primary shadow-[0_0_14px_-1px_rgba(220,38,38,0.8)]" : done ? "bg-[#10B981]" : "bg-[#1E293B]";
        return (
          <li key={s} className="space-y-1.5" data-testid={`step-${s.toLowerCase()}`}>
            <span className={`block h-1.5 rounded-full ${color}`} />
            <span className={`block truncate text-[10px] font-semibold uppercase tracking-wide sm:text-[11px] ${done ? "text-white" : "text-muted-foreground"}`}>
              {s.toLowerCase()}
            </span>
          </li>
        );
      })}
    </ol>
  );
};
