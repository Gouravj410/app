import dayjs from "dayjs";

export const fmtDistance = (m) => (m == null ? "—" : m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(2)} km`);

export const fmtDateTime = (iso) => (iso ? dayjs(iso).format("DD/MM/YYYY hh:mm A") : "—");

export const fmtTime = (iso) => (iso ? dayjs(iso).format("hh:mm:ss A") : "—");

export function timeAgo(iso) {
  if (!iso) return "never";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.round(s)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return fmtDateTime(iso);
}

export const STATUS_META = {
  CREATED: { label: "Created", cls: "bg-[#1E3A8A] text-[#93C5FD]" },
  ALERTING: { label: "Alerting", cls: "bg-[#78350F] text-[#FCD34D]" },
  ACKNOWLEDGED: { label: "Acknowledged", cls: "bg-[#064E3B] text-[#6EE7B7]" },
  RESOLVED: { label: "Resolved", cls: "bg-[#1E293B] text-[#94A3B8]" },
  CANCELLED: { label: "Cancelled", cls: "bg-[#450A0A] text-[#FCA5A5]" },
};

export const ATTEMPT_META = {
  ACCEPTED: { label: "Push accepted by provider", cls: "text-[#6EE7B7]" },
  FAILED: { label: "Push failed", cls: "text-[#FCA5A5]" },
  NOT_CONFIGURED: { label: "Channel not configured", cls: "text-[#FCD34D]" },
};

export const isActive = (status) => ["CREATED", "ALERTING", "ACKNOWLEDGED"].includes(status);
