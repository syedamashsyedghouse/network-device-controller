import {
  BarChart,
  Bar,
  CartesianGrid,
  Cell,
  Legend,
  PieChart,
  Pie,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function HealthChart({ summary }) {
  if (!summary) return null;
  const data = [
    { name: "Online", value: summary.online ?? 0, fill: "#16805b" },
    { name: "Offline", value: summary.offline ?? 0, fill: "#c43d4b" },
    { name: "Unknown", value: summary.unknown ?? 0, fill: "#7a8796" },
  ];
  if (!Object.prototype.hasOwnProperty.call(summary, "online")) return null;

  return (
    <article className="chart-card">
      <h2>Device Health Distribution</h2>
      <div className="chart-wrap">
        <ResponsiveContainer width="100%" height={260}>
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius={58} outerRadius={86} paddingAngle={2}>
              {data.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
            </Pie>
            <Tooltip />
            <Legend />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}

export function ConfigChart({ devices }) {
  if (!Array.isArray(devices)) return null;
  const synced = devices.filter((d) => d.config_sync_status === "synced").length;
  const outOfSync = devices.filter((d) => d.config_sync_status === "out_of_sync").length;
  if (!devices.some((d) => d.config_sync_status)) return null;
  const data = [
    { name: "In Sync", value: synced, fill: "#16805b" },
    { name: "Out of Sync", value: outOfSync, fill: "#d97706" },
  ];

  return (
    <article className="chart-card">
      <h2>Configuration Synchronization</h2>
      <div className="chart-wrap">
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="name" />
            <YAxis allowDecimals={false} />
            <Tooltip />
            <Bar dataKey="value" radius={[4, 4, 0, 0]}>
              {data.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}
