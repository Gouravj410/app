import { STATUS_META } from "@/lib/format";

export const StatusBadge = ({ status, testid }) => {
  const meta = STATUS_META[status] || STATUS_META.CREATED;
  return (
    <span
      data-testid={testid || "status-badge"}
      className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wider ${meta.cls}`}
    >
      {meta.label}
    </span>
  );
};
