import axios from "axios";

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || "";
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, "");

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

export function extractErrorMessage(err) {
  if (!err) return "An unexpected error occurred.";
  const detail = err.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    if (detail.message) return detail.message;
    return JSON.stringify(detail);
  }
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg || String(d)).join(", ");
  }
  return err.message || "Request failed. Please check backend connectivity.";
}

export const churnApi = {
  health: () => api.get("/api/health").then((r) => r.data),
  dashboard: () => api.get("/api/dashboard").then((r) => r.data),
  customers: (params) => api.get("/api/customers", { params }).then((r) => r.data),
  customerDetail: (customerId) =>
    api.get(`/api/customers/${encodeURIComponent(customerId)}`).then((r) => r.data),
  uploadCustomers: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return api
      .post("/api/customers/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  predictSingle: (payload) => api.post("/api/predict", payload).then((r) => r.data),
  predictBatch: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return api
      .post("/api/predict/batch", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  predictions: (params) => api.get("/api/predictions", { params }).then((r) => r.data),
  uploads: (limit = 25) => api.get("/api/uploads", { params: { limit } }).then((r) => r.data),
  modelMetrics: () => api.get("/api/model/metrics").then((r) => r.data),
  modelComparison: () => api.get("/api/model/comparison").then((r) => r.data),
  plotUrl: (plotName) => `${API_BASE_URL}/api/model/plots/${plotName}`,
  exportReport: async (reportType, format = "csv") => {
    const response = await api.get("/api/reports/export", {
      params: { report_type: reportType, format },
      responseType: "blob",
    });
    const ext = format === "json" ? "json" : "csv";
    const blob = new Blob([response.data], {
      type: format === "json" ? "application/json" : "text/csv;charset=utf-8;",
    });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `churnguard_${reportType}_report.${ext}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};

export default api;
