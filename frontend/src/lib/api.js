const RAW_BACKEND_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const API_BASE = RAW_BACKEND_URL ? `${RAW_BACKEND_URL}/api` : "/api";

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

  const response = await fetch(`${API_BASE}${path}`, {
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
    throw new Error(message);
  }

  return data;
}

export const api = {
  health: () => request("/health"),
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
    const res = await fetch(`${API_BASE}/documents/${docId}/file`, {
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
