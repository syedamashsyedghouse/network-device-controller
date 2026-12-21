import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Clock3, MapPin, Network, Settings2, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getDevice, getDeviceStatusHistory } from "../api/deviceApi";
import PageHeading from "../components/common/PageHeading";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import EmptyState from "../components/common/EmptyState";
import DeleteDeviceDialog from "../components/devices/DeleteDeviceDialog";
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
  const navigate = useNavigate();
  const [device, setDevice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);

  function handleDeleted(response) {
    navigate("/devices", {
      replace: true,
      state: {
        notice: response.message || `Device ${device.device_id} deleted successfully.`,
      },
    });
  }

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

  useEffect(() => {
    let active = true;
    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError("");
      try {
        const data = await getDeviceStatusHistory(id);
        if (active) setHistory(data.history || []);
      } catch (requestError) {
        if (active) {
          setHistoryError(
            requestError.userMessage || "Unable to load device status history.",
          );
        }
      } finally {
        if (active) setHistoryLoading(false);
      }
    }
    loadHistory();
    return () => { active = false; };
  }, [id]);

  if (loading) return <Loading label="Loading device details..." />;
  if (error) return <ErrorMessage message={error} />;
  if (!device) return <ErrorMessage message="Device not found." />;

  return (
    <div className="details-page">
      <PageHeading
        eyebrow="DEVICE PROFILE"
        title={device.device_name || device.device_id}
        description="Identity, reachability, and configuration state for this network device."
        actions={
          <>
            <Link className="button secondary" to="/devices"><ArrowLeft size={16} />Devices</Link>
            <Link className="button primary" to={`/devices/${id}/config`}><Settings2 size={16} />Configure</Link>
            <button
              className="button danger"
              type="button"
              onClick={() => setDeleteDialogOpen(true)}
            >
              <Trash2 size={16} />Delete
            </button>
          </>
        }
      />
      <section className="device-profile-band">
        <div className="profile-id">
          <span className="profile-device-icon"><Network size={23} /></span>
          <div><span>Discovered device ID</span><strong>{device.device_id}</strong></div>
        </div>
        <div className="profile-location">
          <MapPin size={16} /><span>{device.location || "Location not configured"}</span>
        </div>
        <div className="profile-endpoint">
          <span>MANAGEMENT ENDPOINT</span>
          <strong>{device.management_ip || "-"}<small>:8080</small></strong>
        </div>
        <StatusBadge value={device.status} />
      </section>
      <section className="details-section">
        <div className="section-heading">
          <div><p className="eyebrow">Device record</p><h2>Details & status</h2></div>
          <span className="detail-seen"><Clock3 size={15} />Last seen {formatTimestamp(device.last_seen)}</span>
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
          <Detail label="Desired Configuration Version" value={device.config_version} />
          <Detail label="Applied Configuration Version" value={device.applied_config_version} />
          <Detail label="Consecutive Failures" value={device.consecutive_failures} />
        </div>
      </section>
      <section className="details-section status-history-section">
        <div className="section-heading">
          <div><p className="eyebrow">REACHABILITY</p><h2>Device Status History</h2></div>
          {!historyLoading && !historyError && (
            <span className="history-count">{history.length} recent {history.length === 1 ? "event" : "events"}</span>
          )}
        </div>
        {historyLoading ? (
          <Loading label="Loading status history..." />
        ) : historyError ? (
          <ErrorMessage message={historyError} />
        ) : history.length === 0 ? (
          <EmptyState
            title="No status history yet"
            description="Status changes from Echo monitoring will appear here."
          />
        ) : (
          <ol className="status-history-list">
            {history.map((event) => (
              <li className="status-history-item" key={event.id}>
                <div className="status-history-transition">
                  {event.previous_status ? (
                    <StatusBadge value={event.previous_status} />
                  ) : (
                    <span className="history-initial">Initial</span>
                  )}
                  <ArrowRight size={15} aria-hidden="true" />
                  <StatusBadge value={event.new_status} />
                </div>
                <div className="status-history-meta">
                  <time dateTime={event.changed_at}>{formatTimestamp(event.changed_at)}</time>
                  {event.reason && <span>{event.reason}</span>}
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>
      <DeleteDeviceDialog
        device={deleteDialogOpen ? device : null}
        onClose={() => setDeleteDialogOpen(false)}
        onDeleted={handleDeleted}
      />
    </div>
  );
}
