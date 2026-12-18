import { useEffect, useState } from "react";
import { ArrowLeft, Settings2 } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { getDevice } from "../api/deviceApi";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import StatusBadge from "../components/common/StatusBadge";
import formatTimestamp from "../utils/formatTimestamp";

function Detail({ label, value }) {
  return (
    <div className="detail-item">
      <span>{label}</span>
      <strong>{value ?? "-"}</strong>
    </div>
  );
}

export default function DeviceDetails() {
  const { id } = useParams();
  const [device, setDevice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const data = await getDevice(id);
        if (active) setDevice(data);
      } catch (requestError) {
        if (active) setError(requestError.userMessage || "Unable to load device details.");
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => { active = false; };
  }, [id]);

  if (loading) return <Loading label="Loading device details..." />;
  if (error) return <ErrorMessage message={error} />;
  if (!device) return <ErrorMessage message="Device not found." />;

  return (
    <div>
      <div className="page-actions">
        <Link className="button secondary" to="/devices"><ArrowLeft size={16} />Back to Devices</Link>
        <Link className="button primary" to={`/devices/${id}/config`}><Settings2 size={16} />Configuration</Link>
      </div>
      <section className="panel details-panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">Device identity</p>
            <h2>{device.device_name || device.device_id}</h2>
          </div>
          <StatusBadge value={device.status} />
        </div>
        <div className="details-grid">
          <Detail label="Device ID" value={device.device_id} />
          <Detail label="Management IP" value={device.management_ip} />
          <Detail label="Device Type" value={device.device_type} />
          <Detail label="MAC Address" value={device.mac_address} />
          <Detail label="Location" value={device.location} />
          <Detail label="Configuration Sync" value={
            <StatusBadge value={device.config_sync_status} type="sync" />
          } />
          <Detail label="Desired Config Version" value={device.config_version} />
          <Detail label="Applied Config Version" value={device.applied_config_version} />
          <Detail label="Last Seen" value={formatTimestamp(device.last_seen)} />
          <Detail label="Consecutive Failures" value={device.consecutive_failures} />
        </div>
      </section>
    </div>
  );
}
