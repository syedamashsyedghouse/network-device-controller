import { useState } from "react";
import { Plus, X } from "lucide-react";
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
    <div className="modal-backdrop" role="presentation">
      <section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="register-title">
        <div className="modal-header">
          <div>
            <p className="eyebrow">Device onboarding</p>
            <h2 id="register-title">Register Device</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <form onSubmit={submit}>
          <label htmlFor="management-ip">Management IP</label>
          <input
            id="management-ip"
            name="management_ip"
            placeholder="192.168.1.10"
            value={managementIp}
            onChange={(event) => setManagementIp(event.target.value)}
            required
            autoFocus
          />
          <ErrorMessage message={error} />
          <div className="modal-actions">
            <button className="button secondary" type="button" onClick={onClose}>Cancel</button>
            <button className="button primary" type="submit" disabled={submitting}>
              <Plus size={17} />
              {submitting ? "Discovering Device..." : "Discover & Register"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
