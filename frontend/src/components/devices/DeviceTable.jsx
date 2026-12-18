import { Link } from "react-router-dom";
import { Settings2 } from "lucide-react";
import StatusBadge from "../common/StatusBadge";

export default function DeviceTable({ devices }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Device ID</th>
            <th>Device Name</th>
            <th>Management IP</th>
            <th>Type</th>
            <th>Status</th>
            <th>Configuration</th>
            <th className="actions-column">Actions</th>
          </tr>
        </thead>
        <tbody>
          {devices.map((device) => (
            <tr key={device.id}>
              <td><Link className="table-link" to={`/devices/${device.id}`}>{device.device_id}</Link></td>
              <td>{device.device_name || "-"}</td>
              <td>{device.management_ip || "-"}</td>
              <td>{device.device_type || "-"}</td>
              <td><StatusBadge value={device.status} /></td>
              <td><StatusBadge value={device.config_sync_status} type="sync" /></td>
              <td className="actions-column">
                <Link className="icon-button" to={`/devices/${device.id}/config`} title="Configure device" aria-label={`Configure ${device.device_name}`}>
                  <Settings2 size={17} />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
