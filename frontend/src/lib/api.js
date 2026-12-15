const RAW_BACKEND_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const API_BASE = RAW_BACKEND_URL ? `${RAW_BACKEND_URL}/api` : "/api";

const statusListeners = new Set();
let currentServerState = "idle"; // "idle" | "waking" | "ready"

function emitServerState(next) {
  if (currentServerState === next) return;
  currentServerState = next;
  statusListeners.forEach((cb) => cb(next));
}

export function subscribeServerStatus(cb) {
  statusListeners.add(cb);
  cb(currentServerState);
  return () => statusListeners.delete(cb);
}

function getToken() {
  return localStorage.getItem("documind_token");
}

export function setToken(token) {
  if (token) {
    localStorage.setItem("documind_token", token);
  } else {
    localStorage.removeItem("documind_token");
  }
}

export function getByokKey() {
  return localStorage.getItem("documind_byok_gemini_key") || "";
}

export function setByokKey(key) {
  const trimmed = (key || "").trim();
  if (trimmed) {
    localStorage.setItem("documind_byok_gemini_key", trimmed);
  } else {
    localStorage.removeItem("documind_byok_gemini_key");
  }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchWithRetry(url, options = {}, { retries = 3, timeoutMs = 45000 } = {}) {
  let lastError;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(url, { ...options, signal: controller.signal });
      clearTimeout(timer);

      const contentType = response.headers.get("content-type") || "";
      const isTransientGateway =
        [502, 503, 504].includes(response.status) && !contentType.includes("application/json");

      if (isTransientGateway && attempt < retries) {
        emitServerState("waking");
        await sleep(2000 * (attempt + 1));
        continue;
      }

      emitServerState("ready");
      return response;
    } catch (err) {
      clearTimeout(timer);
      lastError = err;
      if (attempt < retries) {
        emitServerState("waking");
        await sleep(2000 * (attempt + 1));
        continue;
      }
    }
  }
  throw lastError || new Error("Unable to reach backend server.");
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetchWithRetry(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      (data && typeof data === "object" && data.detail) ||
      (typeof data === "string" && data) ||
      `Request failed (${response.status})`;
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }

  return data;
}

export const api = {
  health: () => request("/health"),
  wakeBackend: () => request("/health").catch(() => null),
  register: (payload) =>
    request("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) =>
    request("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/auth/me"),

  listDocuments: () => request("/documents"),
  uploadDocument: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/documents/upload", { method: "POST", body: formData });
  },
  deleteDocument: (docId) =>
    request(`/documents/${docId}`, { method: "DELETE" }),
  fetchDocumentBlobUrl: async (docId) => {
    const token = getToken();
    const res = await fetchWithRetry(`${API_BASE}/documents/${docId}/file`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error("Could not load PDF preview.");
    }
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },

  listSessions: () => request("/chat/sessions"),
  getSession: (sessionId) => request(`/chat/sessions/${sessionId}`),
  deleteSession: (sessionId) =>
    request(`/chat/sessions/${sessionId}`, { method: "DELETE" }),
  askQuestion: (payload) => {
    const byokKey = getByokKey();
    return request("/chat/ask", {
      method: "POST",
      headers: byokKey ? { "X-Gemini-Api-Key": byokKey } : {},
      body: JSON.stringify(payload),
    });
  },
};
