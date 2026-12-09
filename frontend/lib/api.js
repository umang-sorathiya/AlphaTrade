// API client for backend FastAPI server with JWT Bearer Auth support
const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000/api";

export function getStoredToken() {
  if (typeof window !== "undefined") {
    return localStorage.getItem("alpha_access_token");
  }
  return null;
}

export function setStoredToken(token) {
  if (typeof window !== "undefined") {
    if (token) localStorage.setItem("alpha_access_token", token);
    else localStorage.removeItem("alpha_access_token");
  }
}

async function apiFetch(endpoint, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };

  try {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    });
    if (!res.ok) {
      if (res.status === 401) {
        setStoredToken(null);
        if (typeof window !== "undefined") {
          window.location.href = "/login";
        }
      }
      const err = await res.json().catch(() => ({ detail: "Request failed" }));
      throw new Error(err.detail || `HTTP error ${res.status}`);
    }
    return await res.json();
  } catch (err) {
    console.error(`API Error [${endpoint}]:`, err);
    throw err;
  }
}

// Auth API
export async function loginUser(email, password) {
  const data = await apiFetch("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  if (data.access_token) {
    setStoredToken(data.access_token);
  }
  return data;
}

export async function registerUser(email, password) {
  const data = await apiFetch("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  if (data.access_token) {
    setStoredToken(data.access_token);
  }
  return data;
}

export async function getMe() {
  return apiFetch("/auth/me");
}

// Trading API
export async function getTradeSummary() {
  return apiFetch("/trades/summary");
}

export async function getOpenPositions() {
  return apiFetch("/trades/open");
}

export async function listAccounts() {
  return apiFetch("/accounts/");
}

export async function testAccountConnection(data) {
  return apiFetch("/accounts/test-connection", { method: "POST", body: JSON.stringify(data) });
}

export async function createAccount(data) {
  return apiFetch("/accounts/", { method: "POST", body: JSON.stringify(data) });
}

export async function removeAccount(accountId) {
  return apiFetch(`/accounts/${accountId}`, { method: "DELETE" });
}

export async function listStrategies() {
  return apiFetch("/strategies/");
}

export async function createStrategy(data) {
  return apiFetch("/strategies/", { method: "POST", body: JSON.stringify(data) });
}

export async function deleteStrategy(strategyId) {
  return apiFetch(`/strategies/${strategyId}`, { method: "DELETE" });
}

export async function updateStrategy(strategyId, data) {
  return apiFetch(`/strategies/${strategyId}`, { method: "PUT", body: JSON.stringify(data) });
}

export async function toggleLive(strategyId, accountId, enable, maxPositionSize = 1.0, maxDailyLoss = 200.0) {
  return apiFetch("/strategies/toggle-live", {
    method: "POST",
    body: JSON.stringify({
      strategy_id: strategyId,
      account_id: accountId,
      enable,
      max_position_size: maxPositionSize,
      max_daily_loss: maxDailyLoss,
    }),
  });
}

export async function runBacktest(data) {
  return apiFetch("/backtests/run", { method: "POST", body: JSON.stringify(data) });
}

export async function getBacktestResults(strategyId) {
  return apiFetch(`/backtests/${strategyId}`);
}

export async function listTrades(accountId = null) {
  const url = accountId ? `/trades/?account_id=${accountId}` : "/trades/";
  return apiFetch(url);
}

export async function getRiskStatus() {
  return apiFetch("/risk/");
}

export async function toggleKillSwitch(active, accountId = null) {
  return apiFetch("/risk/kill-switch", {
    method: "POST",
    body: JSON.stringify({ active, account_id: accountId }),
  });
}

export async function updateRiskLimits(limits) {
  return apiFetch("/risk/limits", {
    method: "POST",
    body: JSON.stringify(limits),
  });
}
