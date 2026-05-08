const TOKEN_KEY = "onsai_access_token";
const LEGACY_TOKEN_KEY = "token";
const WORKSPACE_KEY = "workspace_id";

function decodeJwtPayload(token) {
  const raw = String(token || "").trim();
  if (!raw || raw.split(".").length < 2) {
    return null;
  }

  try {
    const payload = raw.split(".")[1];
    const normalized = payload.replace(/-/g, "+").replace(/_/g, "/");
    const padded = normalized + "=".repeat((4 - (normalized.length % 4)) % 4);
    const parsed = JSON.parse(atob(padded));
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

export function saveSessionToken(token) {
  if (!token) {
    console.warn("⚠️ Attempted to save empty token");
    return;
  }
  console.log("💾 Saving session token to localStorage");
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(LEGACY_TOKEN_KEY, token);
  console.log("✅ Token saved successfully");
}

export function getSessionToken() {
  const token = localStorage.getItem(TOKEN_KEY) || localStorage.getItem(LEGACY_TOKEN_KEY);
  console.log("🔍 Getting session token:", token ? "Found" : "Not found");
  return token;
}

export function hasAuthSession() {
  const hasSession = Boolean(getSessionToken());
  console.log("🔐 Has auth session:", hasSession);
  return hasSession;
}

export function saveWorkspaceId(workspaceId) {
  const normalized = String(workspaceId || "").trim();
  if (!normalized) return;
  localStorage.setItem(WORKSPACE_KEY, normalized);
}

export function getWorkspaceId() {
  const existing = localStorage.getItem(WORKSPACE_KEY) || "";
  if (existing) {
    return existing;
  }

  const token = getSessionToken();
  const payload = decodeJwtPayload(token);
  const claim = String(payload?.workspace_id || "").trim();
  if (claim) {
    localStorage.setItem(WORKSPACE_KEY, claim);
    return claim;
  }
  return "";
}

export function clearSessionToken() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(LEGACY_TOKEN_KEY);
  localStorage.removeItem(WORKSPACE_KEY);
}
