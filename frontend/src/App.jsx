import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import Dashboard from "./pages/Dashboard";
import Devices from "./pages/Devices";
import DeviceDetails from "./pages/DeviceDetails";
import DeviceConfiguration from "./pages/DeviceConfiguration";
import Monitoring from "./pages/Monitoring";

const titles = {
  "/": "Dashboard",
  "/devices": "Devices",
  "/monitoring": "Monitoring",
};

export default function App() {
  const location = useLocation();
  let title = titles[location.pathname];
  if (location.pathname.startsWith("/devices/")) {
    title = location.pathname.endsWith("/config")
      ? "Device Configuration"
      : "Device Details";
  }

  return (
    <AppLayout title={title}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/devices" element={<Devices />} />
        <Route path="/devices/:id" element={<DeviceDetails />} />
        <Route path="/devices/:id/config" element={<DeviceConfiguration />} />
        <Route path="/monitoring" element={<Monitoring />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}
