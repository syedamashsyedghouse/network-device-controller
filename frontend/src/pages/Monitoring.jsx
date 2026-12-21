import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Activity, Clock3, Network, RefreshCw, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { getDevices } from "../api/deviceApi";
import PageHeading from "../components/common/PageHeading";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import EmptyState from "../components/common/EmptyState";
import StatusBadge from "../components/common/StatusBadge";
import formatTimestamp from "../utils/formatTimestamp";

export default function Monitoring() {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await getDevices();
      setDevices(data.devices || []);
      setLastUpdated(new Date().toISOString());
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to load monitoring data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    const interval = window.setInterval(load, 60000);
    return () => window.clearInterval(interval);
  }, []);

  const filtered = useMemo(() => {
    const needle = query.toLowerCase();
    return devices.filter((device) =>
      [device.device_id, device.management_ip, device.status]
        .some((value) => String(value || "").toLowerCase().includes(needle)),
    );
  }, [devices, query]);

  const onlineCount = devices.filter((device) => device.status === "online").length;
  const offlineCount = devices.filter((device) => device.status === "offline").length;
  const unknownCount = devices.filter((device) => !["online", "offline"].includes(device.status)).length;
  const failureCount = devices.reduce((total, device) => total + (device.consecutive_failures || 0), 0);

  return (
    <div className="monitoring-page">
      <PageHeading
        eyebrow="NETWORK OPERATIONS"
        title="Monitoring"
        description="Live reachability and health signals from every registered device."
        actions={
          <button className="button secondary" type="button" onClick={load} disabled={loading}>
            <RefreshCw size={16} className={loading ? "icon-spin" : ""} />Refresh
          </button>
        }
      />
      {error && <ErrorMessage message={error} />}
      {(devices.length > 0 || !error) && (
        <>
      <section className="monitoring-pulse">
        <div className="pulse-copy">
          <span className="monitoring-live-dot" />
          <div><strong>Monitoring active</strong><span>Health checks run every 60 seconds</span></div>
        </div>
        <div className="pulse-meta">
          <span><Clock3 size={15} />Last refreshed</span>
          <strong>{formatTimestamp(lastUpdated)}</strong>
        </div>
      </section>
      <section className="monitoring-stats" aria-label="Monitoring summary">
        <div className="monitoring-stat monitoring-stat-online"><span className="stat-icon"><Activity size={17} /></span><div><strong>{onlineCount}</strong><span>Online</span></div></div>
        <div className="monitoring-stat monitoring-stat-offline"><span className="stat-icon"><AlertTriangle size={17} /></span><div><strong>{offlineCount}</strong><span>Offline</span></div></div>
        <div className="monitoring-stat monitoring-stat-unknown"><span className="stat-icon"><Clock3 size={17} /></span><div><strong>{unknownCount}</strong><span>Unknown</span></div></div>
        <div className="monitoring-failures"><span>Consecutive failures across fleet</span><strong>{failureCount}</strong></div>
      </section>
      <section className="monitoring-workspace">
        <div className="monitoring-toolbar">
          <div><p className="eyebrow">DEVICE HEALTH</p><h2>Live device status <span>{devices.length}</span></h2></div>
          <div className="search-box">
            <Search size={17} />
            <input
              aria-label="Search monitored devices"
              placeholder="Search ID, IP or status"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
        </div>
        {loading && !devices.length ? (
          <Loading label="Loading monitoring data..." />
        ) : devices.length === 0 ? (
          <EmptyState title="No monitored devices" description="Register a device to start health monitoring." />
        ) : filtered.length === 0 ? (
          <EmptyState title="No matching devices" description="Try a different search term." />
        ) : (
          <div className="table-wrap">
            <table className="monitoring-table">
              <thead>
                <tr><th>Device</th><th>Management IP</th><th>Health status</th><th>Failed checks</th><th>Last seen</th><th /></tr>
              </thead>
              <tbody>
                {filtered.map((device) => (
                  <tr key={device.id}>
                    <td><Link className="monitoring-device-link" to={`/devices/${device.id}`}><span className="monitor-device-icon"><Network size={16} /></span><strong>{device.device_id}</strong></Link></td>
                    <td><span className="ip-address">{device.management_ip || "-"}</span></td>
                    <td><StatusBadge value={device.status} /></td>
                    <td><span className={`failure-count${device.consecutive_failures ? " has-failures" : ""}`}>{device.consecutive_failures ?? 0}</span></td>
                    <td><span className="table-timestamp">{formatTimestamp(device.last_seen)}</span></td>
                    <td><Link className="monitor-view-link" to={`/devices/${device.id}`}>Details</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
        </>
      )}
    </div>
  );
}
