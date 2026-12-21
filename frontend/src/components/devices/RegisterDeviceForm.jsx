import { useState } from "react";
import { ArrowRight, Network, X } from "lucide-react";
import ErrorMessage from "../common/ErrorMessage";

export default function RegisterDeviceForm({ open, onClose, onRegister }) {
  const [managementIp, setManagementIp] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  async function submit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await onRegister(managementIp.trim());
      setManagementIp("");
      onClose();
    } catch (requestError) {
      setError(requestError.userMessage || "Device registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop onboarding-backdrop" role="presentation">
      <section className="modal-card onboarding-modal" role="dialog" aria-modal="true" aria-labelledby="register-title">
        <div className="modal-header">
          <div>
            <p className="eyebrow">DEVICE ONBOARDING - STEP 1 OF 2</p>
            <h2 id="register-title">Discover a device</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close" disabled={submitting}><X size={18} /></button>
        </div>
        <div className="onboarding-progress" aria-label="Onboarding step">
          <span className="step-active"><b>01</b> Discover</span>
          <span className="step-line" />
          <span><b>02</b> Configure</span>
        </div>
        <div className="onboarding-copy">
          <span className="onboarding-icon"><Network size={20} /></span>
          <p>Enter the reachable management address. The Controller will contact the device and retrieve its identity before it is added.</p>
        </div>
        <form onSubmit={submit} autoComplete="off">
          <label className="form-label" htmlFor="management-ip">Management IP address</label>
          <input
            id="management-ip"
            name="management_ip"
            placeholder="192.168.1.10"
            value={managementIp}
            onChange={(event) => setManagementIp(event.target.value)}
            required
            autoFocus
            disabled={submitting}
            inputMode="decimal"
          />
          <p className="field-hint">Device ID and configuration are discovered or added in the next step.</p>
          <ErrorMessage message={error} />
          <div className="modal-actions">
            <button className="button secondary" type="button" onClick={onClose} disabled={submitting}>Cancel</button>
            <button className="button primary" type="submit" disabled={submitting}>
              {submitting ? <span className="button-spinner" /> : <ArrowRight size={17} />}
              {submitting ? "Discovering..." : "Discover & register"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
