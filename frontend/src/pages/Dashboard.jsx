import { useEffect, useState } from "react";
import { Activity, Network, ServerOff, WifiOff } from "lucide-react";
import { Link } from "react-router-dom";
import { getSummary } from "../api/dashboardApi";
import { getDevices } from "../api/deviceApi";
import SummaryCard from "../components/dashboard/SummaryCard";
import { HealthChart, ConfigChart } from "../components/dashboard/DeviceCharts";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import StatusBadge from "../components/common/StatusBadge";

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [summaryData, deviceData] = await Promise.all([getSummary(), getDevices()]);
      setSummary(summaryData);
      setDevices(deviceData.devices || []);
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);
  if (loading) return <Loading label="Loading dashboard..." />;
  if (error) return <ErrorMessage message={error} />;

  const recent = [...devices].slice(-5).reverse();
  return (
    <div>
      <div className="summary-grid">
        <SummaryCard label="Total Devices" value={summary?.total_devices} icon={Network} tone="blue" />
        <SummaryCard label="Online Devices" value={summary?.online} icon={Activity} tone="green" />
        <SummaryCard label="Offline Devices" value={summary?.offline} icon={ServerOff} tone="red" />
        <SummaryCard label="Unknown Devices" value={summary?.unknown} icon={WifiOff} tone="gray" />
      </div>
      <div className="charts-grid">
        <HealthChart summary={summary} />
        <ConfigChart devices={devices} />
      </div>
      <section className="panel">
        <div className="panel-header">
          <div><p className="eyebrow">Latest records</p><h2>Recent Devices</h2></div>
          <Link className="text-link" to="/devices">View all devices</Link>
        </div>
        {recent.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Device</th><th>Management IP</th><th>Health</th><th>Configuration</th></tr></thead>
              <tbody>{recent.map((device) => (
                <tr key={device.id}>
                  <td><Link className="table-link" to={`/devices/${device.id}`}>{device.device_name || device.device_id}</Link></td>
                  <td>{device.management_ip || "-"}</td>
                  <td><StatusBadge value={device.status} /></td>
                  <td><StatusBadge value={device.config_sync_status} type="sync" /></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : <p className="muted">No devices are registered.</p>}
      </section>
    </div>
  );
}
