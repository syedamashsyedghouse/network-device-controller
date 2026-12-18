import api from "./axios";

export async function getDevices() {
  const { data } = await api.get("/api/devices");
  return data;
}

export async function getDevice(id) {
  const { data } = await api.get(`/api/devices/${id}`);
  return data;
}

export async function registerDevice(managementIp) {
  const { data } = await api.post("/api/devices", {
    management_ip: managementIp,
  });
  return data;
}
