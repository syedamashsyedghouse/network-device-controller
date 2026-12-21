import {
  Cell,
  PieChart,
  Pie,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

export function HealthChart({ summary }) {
  if (!summary) return null;
  const data = [
    { name: "Online", value: summary.online ?? 0, fill: "#3d9271" },
    { name: "Offline", value: summary.offline ?? 0, fill: "#c97078" },
    { name: "Unknown", value: summary.unknown ?? 0, fill: "#aaa3b6" },
  ];
  if (!Object.prototype.hasOwnProperty.call(summary, "online")) return null;
  const total = data.reduce((sum, entry) => sum + entry.value, 0);

  return (
    <article className="chart-card health-chart">
      <div className="section-heading">
        <div><p className="eyebrow">Live fleet</p><h2>Device health</h2></div>
        <span className="chart-period">Current</span>
      </div>
      <div className="chart-wrap health-chart-wrap">
        <ResponsiveContainer width="100%" height={232}>
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              innerRadius={64}
              outerRadius={88}
              paddingAngle={3}
              stroke="none"
            >
              {data.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
            </Pie>
            <Tooltip contentStyle={{ borderRadius: 10, borderColor: "#e9e5ef" }} />
          </PieChart>
        </ResponsiveContainer>
        <div className="chart-center" aria-hidden="true">
          <strong>{total}</strong><span>Devices</span>
        </div>
      </div>
      <div className="chart-legend">
        {data.map((entry) => (
          <div className="legend-item" key={entry.name}>
            <span className="legend-dot" style={{ backgroundColor: entry.fill }} />
            <span>{entry.name}</span><strong>{entry.value}</strong>
          </div>
        ))}
      </div>
    </article>
  );
}

export function ConfigChart({ devices }) {
  if (!Array.isArray(devices)) return null;
  const synced = devices.filter((d) => d.config_sync_status === "synced").length;
  const outOfSync = devices.filter((d) => d.config_sync_status === "out_of_sync").length;
  if (!devices.some((d) => d.config_sync_status)) return null;
  const total = synced + outOfSync;
  const syncedPercent = total ? (synced / total) * 100 : 0;

  return (
    <article className="chart-card sync-chart">
      <div className="section-heading">
        <div><p className="eyebrow">Desired vs applied</p><h2>Configuration sync</h2></div>
        <span className="sync-count">{synced}/{total} synced</span>
      </div>
      <div className="sync-summary">
        <strong>{total ? Math.round(syncedPercent) : 0}<span>%</span></strong>
        <p>of configured devices are in sync</p>
      </div>
      <div className="sync-progress" role="progressbar" aria-valuenow={Math.round(syncedPercent)} aria-valuemin="0" aria-valuemax="100">
        <span style={{ width: `${syncedPercent}%` }} />
      </div>
      <div className="sync-breakdown">
        <div><span className="legend-dot synced-dot" /><span>In sync</span><strong>{synced}</strong></div>
        <div><span className="legend-dot out-of-sync-dot" /><span>Out of sync</span><strong>{outOfSync}</strong></div>
      </div>
      <p className="chart-note">Synchronization status reflects the latest configuration delivery.</p>
    </article>
  );
}
