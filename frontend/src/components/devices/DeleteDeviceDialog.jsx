import { useEffect, useRef, useState } from "react";
import { Trash2, X } from "lucide-react";
import { deleteDevice } from "../../api/deviceApi";
import ErrorMessage from "../common/ErrorMessage";

export default function DeleteDeviceDialog({ device, onClose, onDeleted }) {
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");
  const requestInFlight = useRef(false);

  useEffect(() => {
    setDeleting(false);
    setError("");
    requestInFlight.current = false;
  }, [device]);

  if (!device) return null;

  async function confirmDelete() {
    if (requestInFlight.current) return;
    requestInFlight.current = true;
    setDeleting(true);
    setError("");

    try {
      const response = await deleteDevice(device.id);
      requestInFlight.current = false;
      setDeleting(false);
      onDeleted(response);
    } catch (requestError) {
      setError(requestError.userMessage || "Unable to delete this device.");
      requestInFlight.current = false;
      setDeleting(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation">
      <section
        className="modal-card delete-device-modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="delete-device-title"
        aria-describedby="delete-device-description"
      >
        <div className="modal-header">
          <div>
            <p className="eyebrow">REMOVE DEVICE</p>
            <h2 id="delete-device-title">Delete this device?</h2>
          </div>
          <button
            className="icon-button"
            type="button"
            onClick={onClose}
            aria-label="Close delete confirmation"
            disabled={deleting}
          >
            <X size={18} />
          </button>
        </div>
        <div className="delete-device-content">
          <p id="delete-device-description">
            Remove <strong>{device.device_id}</strong> from the Controller?
          </p>
          <div className="delete-device-warning">
            This permanently removes its Controller configuration and status
            history. The Device service and its on-device configuration will
            not be stopped or changed.
          </div>
          {error && <ErrorMessage message={error} />}
          <div className="delete-device-actions">
            <button
              className="button secondary"
              type="button"
              onClick={onClose}
              disabled={deleting}
              autoFocus
            >
              Cancel
            </button>
            <button
              className="button danger"
              type="button"
              onClick={confirmDelete}
              disabled={deleting}
            >
              {deleting ? <span className="button-spinner" /> : <Trash2 size={16} />}
              {deleting ? "Deleting..." : "Delete device"}
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
