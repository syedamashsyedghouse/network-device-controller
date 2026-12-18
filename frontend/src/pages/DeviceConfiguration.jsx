import { useEffect, useState } from "react";
import { ArrowLeft, Save } from "lucide-react";
import { Link, useLocation, useParams } from "react-router-dom";
import { getDesiredConfig, getActualConfig, updateConfig } from "../api/configApi";
import { getDevice } from "../api/deviceApi";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import StatusBadge from "../components/common/StatusBadge";

const configurationFields = [
  "device_name",
  "mac_address",
  "ssid",
  "vlan_id",
  "location",
  "device_type",
];

function isUnconfigured(config) {
  return (
    config?.config_version === 0 &&
    configurationFields.every(
      (field) => config[field] == null || config[field] === "",
    )
  );
}

function ConfigFields({ config }) {
  const fields = [
    ["Device Name", config?.device_name],
    ["MAC Address", config?.mac_address],
    ["SSID", config?.ssid],
    ["VLAN ID", config?.vlan_id],
    ["Location", config?.location],
    ["Device Type", config?.device_type],
    ["Configuration Version", config?.config_version ?? config?.applied_config_version],
  ];
  return (
    <div className="config-fields">
      {fields.map(([label, value]) => (
        <div key={label}><span>{label}</span><strong>{value ?? "-"}</strong></div>
      ))}
    </div>
  );
}

const emptyForm = {
  device_name: "",
  mac_address: "",
  ssid: "",
  vlan_id: "",
  location: "",
  device_type: "",
};

export default function DeviceConfiguration() {
  const { id } = useParams();
  const location = useLocation();
  const [device, setDevice] = useState(null);
  const [desired, setDesired] = useState(null);
  const [actual, setActual] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [actualError, setActualError] = useState("");

  async function load(showLoading = true) {
    if (showLoading) setLoading(true);
    setError("");
    setActualError("");
    try {
      const [deviceData, desiredData] = await Promise.all([
        getDevice(id),
        getDesiredConfig(id),
      ]);
      setDevice(deviceData);
      setDesired(desiredData);
      setForm({
        device_name: desiredData.device_name || "",
        mac_address: desiredData.mac_address || "",
        ssid: desiredData.ssid || "",
        vlan_id: desiredData.vlan_id ?? "",
        location: desiredData.location || "",
        device_type: desiredData.device_type || "",
      });
      try {
        setActual(await getActualConfig(id));
      } catch (requestError) {
        setActual(null);
        setActualError(requestError.userMessage || "Unable to retrieve the actual configuration.");
      }
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to load device configuration.");
    } finally {
      if (showLoading) setLoading(false);
    }
  }

  useEffect(() => { load(); }, [id]);

  function change(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setResult(null);
    try {
      const response = await updateConfig(id, {
        ...form,
        device_id: device.device_id,
        vlan_id: Number(form.vlan_id),
      });
      setResult(response);
      await load(false);
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to apply configuration.");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <Loading label="Loading configuration..." />;
  if (!device || !desired) {
    return <ErrorMessage message={error || "Device not found."} />;
  }

  const initialConfigurationPending = isUnconfigured(desired);

  return (
    <div>
      <div className="page-actions">
        <Link className="button secondary" to={`/devices/${id}`}><ArrowLeft size={16} />Back to Device</Link>
      </div>
      {location.state?.notice && (
        <div className="success-message" role="status">{location.state.notice}</div>
      )}
      {error && <ErrorMessage message={error} />}
      {initialConfigurationPending && (
        <div className="info-message" role="status">
          Device discovered successfully. Initial configuration is pending.
        </div>
      )}
      {result && (
        <div className={result.delivery?.success ? "success-message" : "warning-message"} role="status">
          <strong>{result.message}</strong>
          {result.delivery?.success
            ? ` Applied version: ${result.delivery.applied_version ?? "-"}`
            : ` Delivery: ${result.delivery?.message || "Failed"}`}
        </div>
      )}
      <section className="panel config-identity">
        <div><span>Device ID</span><strong>{device.device_id}</strong></div>
        <div><span>Management IP</span><strong>{device.management_ip}</strong></div>
      </section>
      <div className="config-sync-header">
        <span>Desired version: {desired.config_version ?? 0}</span>
        <span>Applied version: {desired.applied_config_version ?? 0}</span>
        <StatusBadge value={desired.config_sync_status} type="sync" />
      </div>
      <div className="config-panels">
        <section className="panel config-panel">
          <div className="panel-header"><div><p className="eyebrow">Controller database</p><h2>Desired Configuration</h2></div></div>
          {initialConfigurationPending
            ? <p className="config-pending">The Controller has not stored a configuration for this Device.</p>
            : <ConfigFields config={desired} />}
        </section>
        <section className="panel config-panel">
          <div className="panel-header"><div><p className="eyebrow">Live device</p><h2>Actual Configuration</h2></div></div>
          {actualError ? (
            <ErrorMessage message={actualError} />
          ) : initialConfigurationPending ? (
            <p className="config-pending">No configuration has been applied to this Device yet.</p>
          ) : actual ? (
            <ConfigFields config={actual} />
          ) : (
            <p className="muted">Actual configuration unavailable.</p>
          )}
        </section>
      </div>
      <section className="panel form-panel">
        <div className="panel-header"><div><p className="eyebrow">Update desired state</p><h2>Configuration Update</h2></div></div>
        <form className="config-form" onSubmit={submit}>
          <label>Device Name<input name="device_name" value={form.device_name} onChange={change} required maxLength={100} /></label>
          <label>MAC Address<input name="mac_address" value={form.mac_address} onChange={change} required pattern="^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$" /></label>
          <label>SSID<input name="ssid" value={form.ssid} onChange={change} required maxLength={32} /></label>
          <label>VLAN ID<input name="vlan_id" type="number" min="1" max="4094" value={form.vlan_id} onChange={change} required /></label>
          <label>Location<input name="location" value={form.location} onChange={change} required maxLength={100} /></label>
          <label>Device Type<input name="device_type" value={form.device_type} onChange={change} required maxLength={50} /></label>
          <div className="form-actions">
            <button className="button primary" type="submit" disabled={submitting}>
              <Save size={16} />{submitting ? "Applying..." : "Apply Configuration"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
