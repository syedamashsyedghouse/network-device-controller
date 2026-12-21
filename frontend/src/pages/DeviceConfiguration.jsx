import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Check, CircleHelp, Cpu, Save, Server, X } from "lucide-react";
import { Link, useLocation, useParams } from "react-router-dom";
import { getDesiredConfig, getActualConfig, updateConfig } from "../api/configApi";
import { getDevice } from "../api/deviceApi";
import PageHeading from "../components/common/PageHeading";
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
  ];
  return (
    <div className="config-fields">
      {fields.map(([label, value]) => (
        <div className="config-field" key={label}><span>{label}</span><strong>{value ?? "-"}</strong></div>
      ))}
    </div>
  );
}

function ConfigInputs({ form, onChange }) {
  return (
    <>
      <label>Device Name<input name="device_name" value={form.device_name} onChange={onChange} required maxLength={100} placeholder="e.g. North Wing Access Point" /></label>
      <label>MAC Address<input name="mac_address" value={form.mac_address} onChange={onChange} required pattern="^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$" placeholder="00:1A:2B:3C:4D:5E" /></label>
      <label>SSID<input name="ssid" value={form.ssid} onChange={onChange} required maxLength={32} placeholder="Network name" /></label>
      <label>VLAN ID<input name="vlan_id" type="number" min="1" max="4094" value={form.vlan_id} onChange={onChange} required placeholder="1-4094" /></label>
      <label>Location<input name="location" value={form.location} onChange={onChange} required maxLength={100} placeholder="e.g. Floor 2, East" /></label>
      <label>Device Type<input name="device_type" value={form.device_type} onChange={onChange} required maxLength={50} placeholder="e.g. Wireless access point" /></label>
    </>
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
  const configEditorRef = useRef(null);
  const actualRequestId = useRef(0);
  const [device, setDevice] = useState(null);
  const [desired, setDesired] = useState(null);
  const [actual, setActual] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [actualError, setActualError] = useState("");
  const [actualLoading, setActualLoading] = useState(false);
  const [initialDialogOpen, setInitialDialogOpen] = useState(false);

  async function load(showLoading = true) {
    if (showLoading) setLoading(true);
    setError("");
    setActualError("");
    setActualLoading(true);
    const requestId = ++actualRequestId.current;
    try {
      const [deviceData, desiredData] = await Promise.all([
        getDevice(id),
        getDesiredConfig(id),
      ]);
      if (requestId !== actualRequestId.current) return;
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
      if (location.state?.initialConfiguration && isUnconfigured(desiredData)) {
        setInitialDialogOpen(true);
      }
      getActualConfig(id)
        .then((actualData) => {
          if (requestId === actualRequestId.current) setActual(actualData);
        })
        .catch((requestError) => {
          if (requestId !== actualRequestId.current) return;
          setActual(null);
          setActualError(requestError.userMessage || "Unable to retrieve the actual configuration.");
        })
        .finally(() => {
          if (requestId === actualRequestId.current) setActualLoading(false);
        });
    } catch (requestError) {
      if (requestId === actualRequestId.current) {
        setError(requestError.userMessage || "Unable to load device configuration.");
        setActualLoading(false);
      }
    } finally {
      if (showLoading && requestId === actualRequestId.current) setLoading(false);
    }
  }

  useEffect(() => {
    load();
    return () => { actualRequestId.current += 1; };
  }, [id]);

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
      if (response.delivery?.success) setInitialDialogOpen(false);
      await load(false);
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to apply configuration.");
    } finally {
      setSubmitting(false);
    }
  }

  function deferInitialConfiguration() {
    setInitialDialogOpen(false);
    window.setTimeout(() => {
      configEditorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 0);
  }

  if (loading) return <Loading label="Loading configuration..." />;
  if (!device || !desired) {
    return <ErrorMessage message={error || "Device not found."} />;
  }

  const initialConfigurationPending = isUnconfigured(desired);
  const showInitialSetup = initialDialogOpen && initialConfigurationPending;

  return (
    <div className="configuration-page">
      <PageHeading
        eyebrow={`DEVICE CONFIGURATION - ${device.device_id}`}
        title="Configuration"
        description="Compare the Controller's intended settings with the values currently applied on the device."
        actions={<Link className="button secondary" to={`/devices/${id}`}><ArrowLeft size={16} />Device profile</Link>}
      />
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
          {result.delivery?.success && <Check size={17} />}
          <strong>{result.message}</strong>
          {result.delivery?.success
            ? ` Applied version: ${result.delivery.applied_version ?? "-"}`
            : ` Delivery: ${result.delivery?.message || "Failed"}`}
        </div>
      )}
      <section className="config-identity-strip">
        <div className="identity-primary">
          <span className="identity-icon"><Cpu size={18} /></span>
          <span><small>DEVICE ID</small><strong>{device.device_id}</strong></span>
        </div>
        <span className="identity-divider" />
        <div><small>MANAGEMENT IP</small><strong>{device.management_ip}</strong></div>
        <div className="identity-immutable"><CircleHelp size={15} /><span>Management IP is fixed at onboarding</span></div>
      </section>
      <section className="config-state-strip">
        <div className="config-state-title">
          <p className="eyebrow">Synchronization state</p>
          <StatusBadge value={desired.config_sync_status} type="sync" />
        </div>
        <div className="version-pair">
          <div><span>Desired version</span><strong>v{desired.config_version ?? 0}</strong></div>
          <span className="version-connector" />
          <div><span>Applied version</span><strong>v{desired.applied_config_version ?? 0}</strong></div>
        </div>
      </section>
      <div className="config-panels">
        <section className="panel config-panel">
          <div className="config-panel-header">
            <span className="config-panel-icon desired-icon"><Server size={19} /></span>
            <div><p className="eyebrow">CONTROLLER - INTENDED STATE</p><h2>Desired configuration</h2></div>
            <span className="config-panel-version">v{desired.config_version ?? 0}</span>
          </div>
          {initialConfigurationPending
            ? <p className="config-pending">The Controller has not stored a configuration for this device.</p>
            : <ConfigFields config={desired} />}
        </section>
        <section className="panel config-panel">
          <div className="config-panel-header">
            <span className="config-panel-icon actual-icon"><Cpu size={19} /></span>
            <div><p className="eyebrow">DEVICE - APPLIED STATE</p><h2>Actual configuration</h2></div>
            <span className="config-panel-version">v{desired.applied_config_version ?? 0}</span>
          </div>
          {actualError ? (
            <ErrorMessage message={actualError} />
          ) : actualLoading ? (
            <Loading label="Reading device configuration..." />
          ) : initialConfigurationPending ? (
            <p className="config-pending">No configuration has been applied to this device yet.</p>
          ) : actual ? (
            <ConfigFields config={actual} />
          ) : (
            <p className="muted">Actual configuration unavailable.</p>
          )}
        </section>
      </div>
      {!showInitialSetup && (
        <section className="form-panel">
          <div className="form-section-heading">
            <div>
              <p className="eyebrow">EDIT DESIRED STATE</p>
              <h2>Apply configuration</h2>
              <p>Changes are saved by the Controller and then sent to the device.</p>
            </div>
          </div>
          <form ref={configEditorRef} className="config-form" onSubmit={submit}>
            <ConfigInputs form={form} onChange={change} />
            <div className="form-actions">
              <button className="button primary" type="submit" disabled={submitting}>
                <Save size={16} />{submitting ? "Applying..." : "Apply Configuration"}
              </button>
            </div>
          </form>
        </section>
      )}
      {showInitialSetup && (
        <div className="modal-backdrop initial-config-backdrop" role="presentation">
          <section className="modal-card initial-config-modal" role="dialog" aria-modal="true" aria-labelledby="initial-config-title">
            <div className="modal-header">
              <div>
                <p className="eyebrow">DEVICE DISCOVERED · INITIAL SETUP</p>
                <h2 id="initial-config-title">Configure this device</h2>
                <p className="initial-config-intro">
                  Set its first configuration now. The Controller will save these values and apply them to the device.
                </p>
              </div>
              <button className="icon-button" type="button" onClick={deferInitialConfiguration} aria-label="Close initial configuration" disabled={submitting}><X size={18} /></button>
            </div>
            <div className="initial-device-summary">
              <span className="identity-icon"><Cpu size={18} /></span>
              <span><small>DEVICE ID</small><strong>{device.device_id}</strong></span>
              <span className="initial-device-ip"><small>MANAGEMENT IP</small><strong>{device.management_ip}</strong></span>
            </div>
            {error && <ErrorMessage message={error} />}
            {result && !result.delivery?.success && (
              <div className="warning-message" role="status">
                <strong>{result.message}</strong>
                <span>Delivery: {result.delivery?.message || "Failed"}</span>
              </div>
            )}
            <form className="config-form initial-config-form" onSubmit={submit}>
              <ConfigInputs form={form} onChange={change} />
              <div className="initial-config-actions">
                <button className="button secondary" type="button" onClick={deferInitialConfiguration} disabled={submitting}>Configure later</button>
                <button className="button primary" type="submit" disabled={submitting}>
                  <Save size={16} />{submitting ? "Applying..." : "Save & apply"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
