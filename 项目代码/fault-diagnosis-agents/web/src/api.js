const baseURL = import.meta.env.VITE_API_BASE_URL || "/api";

async function request(path, options = {}) {
  const response = await fetch(`${baseURL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const text = await response.text();
  let body = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = { detail: text };
    }
  }
  if (!response.ok) {
    const detail = body?.detail || `请求失败（${response.status}）`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return body;
}

export function formatTime(value) {
  if (!value) return "—";
  let text = String(value);
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text) && !/[zZ]|[+-]\d{2}:\d{2}$/.test(text)) {
    text += "Z";
  }
  const date = new Date(text);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("zh-CN", { hour12: false });
}

export function formatProbability(value) {
  const number = Number(value);
  if (Number.isNaN(number)) return "—";
  return number <= 1 ? `${(number * 100).toFixed(1)}%` : `${number.toFixed(1)}%`;
}

export const api = {
  health() {
    return request("/health");
  },
  devices() {
    return request("/devices");
  },
  status() {
    return request("/status");
  },
  sensorLogs(params = {}) {
    const query = new URLSearchParams(params);
    return request(`/sensor_logs?${query.toString()}`);
  },
  faultLogs(params = {}) {
    const query = new URLSearchParams(params);
    return request(`/fault_logs?${query.toString()}`);
  },
  workOrders(params = {}) {
    const query = new URLSearchParams(params);
    return request(`/work_orders?${query.toString()}`);
  },
  reports(params = {}) {
    const query = new URLSearchParams(params);
    return request(`/reports?${query.toString()}`);
  },
  lines() {
    return request("/lines");
  },
  reportOutput(orderNo, pieces) {
    return request(`/production_orders/${encodeURIComponent(orderNo)}/output`, {
      method: "POST",
      body: JSON.stringify({ pieces }),
    });
  },
  qualityAlerts(params = {}) {
    const query = new URLSearchParams(params);
    return request(`/quality_alerts?${query.toString()}`);
  },
  energy(params = {}) {
    const query = new URLSearchParams(params);
    return request(`/energy?${query.toString()}`);
  },
  spares() {
    return request("/spares");
  },
  maintenance() {
    return request("/maintenance");
  },
  workflowRuns() {
    return request("/workflow/runs");
  },
  workflowRun(runId) {
    return request(`/workflow/runs/${runId}`);
  },
  handover() {
    return request("/handover");
  },
  confirmHandover() {
    return request("/handover/confirm", { method: "POST", body: JSON.stringify({}) });
  },
  completeCalibration(deviceId, channel) {
    return request(`/calibrations/${encodeURIComponent(deviceId)}/${encodeURIComponent(channel)}`, {
      method: "POST",
    });
  },
  runDiagnosis() {
    return request("/run_diagnosis", { method: "POST" });
  },
  updateWorkOrder(orderNumber, payload) {
    return request(`/work_orders/${encodeURIComponent(orderNumber)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  updateQuality(alertId, result) {
    return request(`/quality_alerts/${alertId}`, {
      method: "PATCH",
      body: JSON.stringify({ result }),
    });
  },
};
