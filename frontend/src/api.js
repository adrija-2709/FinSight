const BASE = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");
const TOKEN_KEY = "finsight_token";

let unauthorizedHandler = null;

export function onUnauthorized(fn) {
  unauthorizedHandler = fn;
}

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {}
}

function withToken(url) {
  const token = getToken();
  if (!token) return url;
  const sep = url.includes("?") ? "&" : "?";
  return `${url}${sep}token=${encodeURIComponent(token)}`;
}

async function req(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && path !== "/auth/login" && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = err.detail;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  authStatus: () => req("/auth/status"),
  login: (pin) => req("/auth/login", { method: "POST", body: JSON.stringify({ pin }) }),

  getSettings: () => req("/settings"),
  updateSettings: (body) => req("/settings", { method: "PUT", body: JSON.stringify(body) }),

  getCategories: () => req("/categories"),
  createCategory: (body) => req("/categories", { method: "POST", body: JSON.stringify(body) }),
  updateCategory: (id, body) => req(`/categories/${id}`, { method: "PUT", body: JSON.stringify(body) }),

  getTransactions: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return req(`/transactions${qs ? `?${qs}` : ""}`);
  },
  createTransaction: (body) => req("/transactions", { method: "POST", body: JSON.stringify(body) }),
  updateTransaction: (id, body) => req(`/transactions/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteTransaction: (id) => req(`/transactions/${id}`, { method: "DELETE" }),
  importCsv: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return req("/transactions/import", { method: "POST", body: fd });
  },
  exportCsvUrl: () => withToken(`${BASE}/transactions/export`),

  getGoals: () => req("/goals"),
  createGoal: (body) => req("/goals", { method: "POST", body: JSON.stringify(body) }),
  updateGoal: (id, body) => req(`/goals/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  contributeGoal: (id, body) => req(`/goals/${id}/contribute`, { method: "POST", body: JSON.stringify(body) }),
  deleteGoal: (id) => req(`/goals/${id}`, { method: "DELETE" }),

  getSummary: (period) => req(`/dashboard/summary?period=${period}`),
  getAdvisor: () => req("/advisor"),
  getAdvisorPresets: () => req("/advisor/presets"),
  analyzeAdvisor: (force = false) =>
    req(`/advisor/analyze?force=${force ? "true" : "false"}`, { method: "POST" }),
  seabornUrl: (name, params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return withToken(`${BASE}/seaborn/${name}.png${qs ? `?${qs}` : ""}`);
  },
  seabornJpgUrl: (name, params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return withToken(`${BASE}/seaborn/${name}.jpg${qs ? `?${qs}` : ""}`);
  },
};

export function fmtMoney(amount, symbol = "₹") {
  const val = Number(amount || 0);
  const abs = Math.abs(val);
  const formatted = abs.toLocaleString("en-IN", { maximumFractionDigits: 0 });
  return `${val < 0 ? "-" : ""}${symbol}${formatted}`;
}
