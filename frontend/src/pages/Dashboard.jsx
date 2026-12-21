import { useEffect, useState } from "react";
import { Activity, ArrowUpRight, CircleDot, Network, RefreshCw, ServerOff } from "lucide-react";
import { Link } from "react-router-dom";
import { getSummary } from "../api/dashboardApi";
import { getDevices } from "../api/deviceApi";
import PageHeading from "../components/common/PageHeading";
import SummaryCard from "../components/dashboard/SummaryCard";
import { HealthChart, ConfigChart } from "../components/dashboard/DeviceCharts";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import StatusBadge from "../components/common/StatusBadge";
import formatTimestamp from "../utils/formatTimestamp";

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

  const recent = [...devices].slice(-5).reverse();
  const configuredDevices = devices.filter((device) => device.config_sync_status);
  const synced = configuredDevices.filter((device) => device.config_sync_status === "synced").length;
  const online = summary?.online ?? 0;
  const total = summary?.total_devices ?? 0;
  const healthPercent = total ? (online / total) * 100 : 0;

  return (
    <div className="dashboard-page">
      <PageHeading
        eyebrow="NETWORK OVERVIEW"
        title="Your network, at a glance."
        description="A clear view of device health and configuration state across your fleet."
        actions={
          <button className="button secondary" type="button" onClick={load} disabled={loading}>
            <RefreshCw size={16} className={loading ? "icon-spin" : ""} />Refresh
          </button>
        }
      />
      {error && <ErrorMessage message={error} />}
      {loading && !summary ? (
        <Loading label="Loading network overview..." />
      ) : summary && (
        <>
          <section className="health-banner" aria-label="Fleet health summary">
            <div className="health-banner-copy">
              <span className="banner-kicker"><span className="pulse-dot" /> FLEET HEALTH</span>
              <h2>{online} of {total} devices are online</h2>
              <p>{total ? `${Math.round(healthPercent)}% of your registered fleet is responding.` : "Register a device to start building your network view."}</p>
              <div className="health-progress" role="progressbar" aria-valuenow={Math.round(healthPercent)} aria-valuemin="0" aria-valuemax="100">
                <span style={{ width: `${healthPercent}%` }} />
              </div>
              <div className="health-progress-labels"><span>Network availability</span><strong>{Math.round(healthPercent)}%</strong></div>
            </div>
            <div className="health-banner-mark" aria-hidden="true"><Network size={74} strokeWidth={1} /></div>
            <Link to="/monitoring" className="banner-link">Open monitoring <ArrowUpRight size={16} /></Link>
          </section>

          <section className="summary-grid" aria-label="Network metrics">
            <SummaryCard label="Total devices" value={summary.total_devices} icon={Network} tone="violet" />
            <SummaryCard label="Online now" value={summary.online} icon={Activity} tone="green" />
            <SummaryCard label="Offline" value={summary.offline} icon={ServerOff} tone="rose" />
            <SummaryCard label="Configuration synced" value={synced} icon={CircleDot} tone="lavender" />
          </section>

          <section className="dashboard-insights">
            <HealthChart summary={summary} />
            <ConfigChart devices={devices} />
          </section>

          <section className="activity-section">
            <div className="section-heading activity-heading">
              <div><p className="eyebrow">Fleet register</p><h2>Recent device activity</h2></div>
              <Link className="text-link" to="/devices">All devices <ArrowUpRight size={15} /></Link>
            </div>
            {recent.length ? (
              <div className="activity-list">
                {recent.map((device) => (
                  <article className="activity-row" key={device.id}>
                    <span className={`activity-mark status-mark-${device.status || "unknown"}`}><Network size={17} /></span>
                    <div className="activity-device">
                      <Link to={`/devices/${device.id}`}>{device.device_name || device.device_id}</Link>
                      <span>{device.management_ip || "Management IP not set"}</span>
                    </div>
                    <div className="activity-seen"><span>Last seen</span><strong>{formatTimestamp(device.last_seen)}</strong></div>
                    <StatusBadge value={device.status} />
                    <Link className="row-arrow" to={`/devices/${device.id}`} aria-label={`View ${device.device_id}`}><ArrowUpRight size={17} /></Link>
                  </article>
                ))}
              </div>
            ) : (
              <div className="inline-empty"><Network size={20} /><span>No devices registered yet. Add a device to see activity here.</span><Link to="/devices">Go to devices</Link></div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
