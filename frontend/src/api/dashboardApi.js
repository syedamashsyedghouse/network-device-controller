import api from "./axios";

export async function getSummary() {
  const { data } = await api.get("/api/summary");
  return data;
}
