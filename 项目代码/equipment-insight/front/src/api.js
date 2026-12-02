export function currentActor() {
  return localStorage.getItem("insight-actor") || "";
}

export function saveActor(name) {
  localStorage.setItem("insight-actor", name.trim());
}

export async function api(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    "X-Actor": encodeURIComponent(currentActor()),
    ...(options.headers || {}),
  };
  const response = await fetch("/api/v1" + path, { ...options, headers });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.detail;
    const message = body.message || detail?.message || detail?.code || "请求失败";
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return body;
}
