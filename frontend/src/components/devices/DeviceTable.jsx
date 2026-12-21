import { Link } from "react-router-dom";
import { ArrowUpRight, Settings2, Trash2 } from "lucide-react";
import StatusBadge from "../common/StatusBadge";
import formatTimestamp from "../../utils/formatTimestamp";

export default function DeviceTable({ devices, onDelete }) {
  return (
    <div className="table-wrap devices-table-wrap">
      <table>
        <thead>
          <tr>
            <th>Device ID</th>
            <th>Management IP</th>
            <th>Health</th>
            <th>Configuration</th>
            <th>Last seen</th>
            <th className="actions-column">Actions</th>
          </tr>
        </thead>
        <tbody>
          {devices.map((device) => (
            <tr key={device.id}>
              <td>
                <Link className="device-id-link" to={`/devices/${device.id}`}>
                  <span className="device-table-icon"><Settings2 size={16} /></span>
                  <span><strong>{device.device_id}</strong><small>{device.device_name || "Configuration pending"}</small></span>
                </Link>
              </td>
              <td><span className="ip-address">{device.management_ip || "-"}</span></td>
              <td><StatusBadge value={device.status} /></td>
              <td><StatusBadge value={device.config_sync_status} type="sync" /></td>
              <td><span className="table-timestamp">{formatTimestamp(device.last_seen)}</span></td>
              <td className="actions-column">
                <div className="device-row-actions">
                  <Link className="icon-button" to={`/devices/${device.id}/config`} title="Open device configuration" aria-label={`Configure ${device.device_id}`}>
                    <ArrowUpRight size={17} />
                  </Link>
                  <button
                    className="icon-button delete-device-action"
                    type="button"
                    onClick={() => onDelete(device)}
                    title={`Delete ${device.device_id}`}
                    aria-label={`Delete ${device.device_id}`}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
