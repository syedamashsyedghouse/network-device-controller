import api from "./axios";

export async function getDesiredConfig(id) {
  const { data } = await api.get(`/api/devices/${id}/config`);
  return data;
}

export async function getActualConfig(id) {
  const { data } = await api.get(`/api/devices/${id}/config/actual`);
  return data;
}

export async function updateConfig(id, config) {
  const { data } = await api.put(`/api/devices/${id}/config`, config);
  return data;
}
