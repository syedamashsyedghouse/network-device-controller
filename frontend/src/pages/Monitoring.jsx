import { useEffect, useMemo, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { getDevices } from "../api/deviceApi";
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

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await getDevices();
      setDevices(data.devices || []);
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

  return (
    <section className="panel">
      <div className="panel-header device-toolbar">
        <div className="search-box">
          <Search size={17} />
          <input
            aria-label="Search monitored devices"
            placeholder="Search monitoring..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </div>
        <button className="button secondary" type="button" onClick={load} disabled={loading}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>
      {loading && !devices.length ? (
        <Loading label="Loading monitoring data..." />
      ) : error ? (
        <ErrorMessage message={error} />
      ) : devices.length === 0 ? (
        <EmptyState title="No monitored devices" description="Register a device to start health monitoring." />
      ) : filtered.length === 0 ? (
        <EmptyState title="No matching devices" description="Try a different search term." />
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Device ID</th>
                <th>Management IP</th>
                <th>Health Status</th>
                <th>Consecutive Failures</th>
                <th>Last Seen</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((device) => (
                <tr key={device.id}>
                  <td><strong>{device.device_id}</strong></td>
                  <td>{device.management_ip || "-"}</td>
                  <td><StatusBadge value={device.status} /></td>
                  <td>{device.consecutive_failures ?? 0}</td>
                  <td>{formatTimestamp(device.last_seen)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
