const labels = {
  online: "Online",
  offline: "Offline",
  unknown: "Unknown",
  synced: "Synced",
  out_of_sync: "Out of sync",
};

export default function StatusBadge({ value, type = "status" }) {
  const normalized = String(value || "unknown").toLowerCase();
  return (
    <span className={`status-badge ${type}-${normalized}`}>
      <span className="status-dot" />
      {labels[normalized] || value || "Unknown"}
    </span>
  );
}
