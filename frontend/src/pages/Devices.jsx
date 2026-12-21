import { useEffect, useMemo, useState } from "react";
import { Plus, RefreshCw, Search } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { getDevices, registerDevice } from "../api/deviceApi";
import PageHeading from "../components/common/PageHeading";
import DeviceTable from "../components/devices/DeviceTable";
import RegisterDeviceForm from "../components/devices/RegisterDeviceForm";
import DeleteDeviceDialog from "../components/devices/DeleteDeviceDialog";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import EmptyState from "../components/common/EmptyState";

export default function Devices() {
  const navigate = useNavigate();
  const location = useLocation();
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(location.state?.notice || "");
  const [query, setQuery] = useState("");
  const [registrationOpen, setRegistrationOpen] = useState(false);
  const [deviceToDelete, setDeviceToDelete] = useState(null);

  async function load(showLoading = true) {
    if (showLoading) setLoading(true);
    setError("");
    try {
      const data = await getDevices();
      setDevices(data.devices || []);
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to load devices.");
    } finally {
      if (showLoading) setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleRegister(managementIp) {
    const response = await registerDevice(managementIp);
    navigate(`/devices/${response.id}/config`, {
      state: {
        notice: `${response.message || "Device registered successfully."} Initial configuration is pending.`,
        initialConfiguration: true,
      },
    });
  }

  async function handleDeleted(response) {
    const deletedDevice = deviceToDelete;
    setDeviceToDelete(null);
    setDevices((current) =>
      current.filter((device) => device.id !== deletedDevice.id),
    );
    setNotice(
      response.message || `Device ${deletedDevice.device_id} deleted successfully.`,
    );
    await load(false);
  }

  const filtered = useMemo(() => {
    const needle = query.toLowerCase();
    return devices.filter((device) =>
      [device.device_id, device.device_name, device.management_ip, device.device_type, device.status]
        .some((value) => String(value || "").toLowerCase().includes(needle)),
    );
  }, [devices, query]);

  return (
    <div className="devices-page">
      <PageHeading
        eyebrow="DEVICE INVENTORY"
        title="Devices"
        description="Discover, organize, and configure the hardware connected to your network."
        actions={
          <button className="button primary add-device-button" type="button" onClick={() => setRegistrationOpen(true)}>
            <Plus size={17} />Add device
          </button>
        }
      />
      {notice && <div className="success-message" role="status">{notice}</div>}
      <section className="inventory-section">
        <div className="inventory-toolbar">
          <div className="search-box">
            <Search size={17} />
            <input
              aria-label="Search devices"
              placeholder="Search devices..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
            <span className="inventory-count">{devices.length}</span>
          </div>
          <div className="toolbar-actions">
            <span className="inventory-caption">Registered devices</span>
            <button className="icon-button refresh-button" type="button" onClick={load} disabled={loading} aria-label="Refresh devices" title="Refresh devices">
              <RefreshCw size={16} />
            </button>
          </div>
        </div>
        {error && <ErrorMessage message={error} />}
        {loading ? (
          <Loading label="Loading devices..." />
        ) : error && !devices.length ? null : (
          devices.length === 0 ? (
            <EmptyState title="No devices registered" description="Register a reachable device to begin monitoring." />
          ) : filtered.length === 0 ? (
            <EmptyState title="No matching devices" description="Try a different search term." />
          ) : (
            <DeviceTable
              devices={filtered}
              onDelete={setDeviceToDelete}
            />
          )
        )}
      </section>
      <RegisterDeviceForm
        open={registrationOpen}
        onClose={() => setRegistrationOpen(false)}
        onRegister={handleRegister}
      />
      <DeleteDeviceDialog
        device={deviceToDelete}
        onClose={() => setDeviceToDelete(null)}
        onDeleted={handleDeleted}
      />
    </div>
  );
}
