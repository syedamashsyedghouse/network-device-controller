import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  timeout: 15000,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (!error.response) {
      error.userMessage =
        error.code === "ECONNABORTED"
          ? "The request timed out. Please try again."
          : "The backend is unavailable. Confirm that FastAPI is running.";
    } else {
      const detail = error.response.data?.detail;
      error.userMessage =
        typeof detail === "string"
          ? detail
          : detail?.message || "The server could not complete the request.";
    }
    return Promise.reject(error);
  },
);

export default api;
