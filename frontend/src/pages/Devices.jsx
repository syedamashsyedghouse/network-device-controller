import { useEffect, useMemo, useState } from "react";
import { Plus, RefreshCw, Search } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { getDevices, registerDevice } from "../api/deviceApi";
import DeviceTable from "../components/devices/DeviceTable";
import RegisterDeviceForm from "../components/devices/RegisterDeviceForm";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import EmptyState from "../components/common/EmptyState";

export default function Devices() {
  const navigate = useNavigate();
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [registrationOpen, setRegistrationOpen] = useState(false);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await getDevices();
      setDevices(data.devices || []);
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to load devices.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleRegister(managementIp) {
    const response = await registerDevice(managementIp);
    navigate(`/devices/${response.id}/config`, {
      state: {
        notice: `${response.message || "Device registered successfully."} Initial configuration is pending.`,
      },
    });
  }

  const filtered = useMemo(() => {
    const needle = query.toLowerCase();
    return devices.filter((device) =>
      [device.device_id, device.device_name, device.management_ip, device.device_type, device.status]
        .some((value) => String(value || "").toLowerCase().includes(needle)),
    );
  }, [devices, query]);

  return (
    <div>
      <section className="panel">
        <div className="panel-header device-toolbar">
          <div className="search-box">
            <Search size={17} />
            <input
              aria-label="Search devices"
              placeholder="Search devices..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
          <div className="toolbar-actions">
            <button className="button secondary" type="button" onClick={load} disabled={loading}>
              <RefreshCw size={16} />
              Refresh
            </button>
            <button className="button primary" type="button" onClick={() => setRegistrationOpen(true)}>
              <Plus size={17} />
              Register Device
            </button>
          </div>
        </div>
        {loading ? (
          <Loading label="Loading devices..." />
        ) : error ? (
          <ErrorMessage message={error} />
        ) : devices.length === 0 ? (
          <EmptyState title="No devices registered" description="Register a reachable device to begin monitoring." />
        ) : filtered.length === 0 ? (
          <EmptyState title="No matching devices" description="Try a different search term." />
        ) : (
          <DeviceTable devices={filtered} />
        )}
      </section>
      <RegisterDeviceForm
        open={registrationOpen}
        onClose={() => setRegistrationOpen(false)}
        onRegister={handleRegister}
      />
    </div>
  );
}
