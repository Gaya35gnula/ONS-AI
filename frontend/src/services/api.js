import { clearSessionToken, getSessionToken, getWorkspaceId } from "./session";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const hasBody = Boolean(options.body);
  const token = getSessionToken();
  const workspaceId = getWorkspaceId();
  const response = await fetch(`${API_URL}${path}`, {
    headers: {
      ...(hasBody ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(workspaceId ? { "x-workspace-id": workspaceId } : {}),
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    if (response.status === 401) {
      clearSessionToken();
      if (typeof window !== "undefined" && window.location.pathname !== "/login") {
        window.location.assign("/login");
      }
      throw new Error("Session expired. Please sign in again.");
    }
    const payload = await response.json().catch(() => null);
    const detail = typeof payload?.detail === "string" ? payload.detail : `Request failed (${response.status})`;
    throw new Error(detail);
  }

  return response.status === 204 ? null : response.json();
}

export async function fetchEmployees() {
  return request("/employees");
}

export async function fetchTasks() {
  return request("/tasks");
}

export async function createTask(data) {
  const description = (data.description || data.title || "New Task").trim();
  const employeeId = data.employee_id || data.assigned_employee_id;
  return request("/tasks", {
    method: "POST",
    body: JSON.stringify({
      title: data.title || description,
      description,
      employee_id: employeeId,
      workflow_id: data.workflow_id,
      task_type: data.task_type || "general",
    }),
  });
}

export async function fetchTools() {
  return request("/tools");
}

export async function fetchToolCatalog() {
  return request("/api/tools");
}

export async function fetchToolConnectionStatus({ tool, workspaceId }) {
  if (!tool) {
    throw new Error("tool is required");
  }
  const resolvedWorkspaceId = workspaceId || getWorkspaceId();
  const suffix = resolvedWorkspaceId
    ? `?workspace_id=${encodeURIComponent(resolvedWorkspaceId)}`
    : "";
  return request(`/api/tools/${encodeURIComponent(tool)}/status${suffix}`);
}

export async function connectTool(data) {
  return request("/tools", {
    method: "POST",
    body: JSON.stringify({
      name: data.name,
      description: data.description || `${data.name} integration`,
      allowed_operations: data.allowed_operations || [],
      blocked_operations: data.blocked_operations || [],
      risk_level: data.risk_level || "medium",
      approval_required: Boolean(data.approval_required),
    }),
  });
}

export async function startToolConnect({ tool, workspaceId, connectionName, redirectUri }) {
  const resolvedWorkspaceId = workspaceId || getWorkspaceId();
  const params = new URLSearchParams();
  if (resolvedWorkspaceId) params.set("workspace_id", resolvedWorkspaceId);
  if (connectionName) params.set("connection_name", connectionName);
  if (redirectUri) params.set("redirect_uri", redirectUri);
  const query = params.toString();
  const suffix = query ? `?${query}` : "";
  return request(`/api/tools/${encodeURIComponent(tool)}/connect/start${suffix}`);
}

export async function createNangoSessionToken({ allowedIntegrations = [], userId, orgId } = {}) {
  return request("/api/nango/session-token", {
    method: "POST",
    body: JSON.stringify({
      allowed_integrations: allowedIntegrations,
      user_id: userId,
      org_id: orgId,
    }),
  });
}

export function buildOAuthStartUrl({ tool, workspaceId, connectionName, redirectUri }) {
  if (!tool) {
    throw new Error("tool is required");
  }
  const token = getSessionToken();
  if (!token) {
    throw new Error("You must be signed in to connect tools.");
  }

  const resolvedWorkspaceId = workspaceId || getWorkspaceId();
  const params = new URLSearchParams();
  params.set("token", token);
  if (resolvedWorkspaceId) params.set("workspace_id", resolvedWorkspaceId);
  if (connectionName) params.set("connection_name", connectionName);
  if (redirectUri) params.set("redirect_uri", redirectUri);

  return `${API_URL}/api/oauth/${encodeURIComponent(tool)}/start?${params.toString()}`;
}

export async function fetchArtifacts() {
  return request("/artifacts");
}

export async function fetchKnowledge() {
  return request("/knowledge-sources");
}

export async function createKnowledge(data) {
  const normalizedType = ["pdf", "doc", "url", "wiki"].includes(data.type) ? data.type : "doc";
  const sourceUri = (data.source_uri || data.content || "").trim() || `source://${Date.now()}`;
  return request("/knowledge-sources", {
    method: "POST",
    body: JSON.stringify({
      type: normalizedType,
      source_uri: sourceUri,
      version: data.version || "v1",
    }),
  });
}

export async function deleteKnowledgeSource(sourceId) {
  return request(`/knowledge-sources/${sourceId}`, {
    method: "DELETE",
  });
}

export async function fetchLogs() {
  return request("/logs");
}

export async function fetchMemory(employeeId) {
  return request(`/memory/${employeeId}`);
}

export async function fetchTrainingProfiles(workspaceId) {
  if (!workspaceId) {
    return request("/training-profiles");
  }
  return request(`/training-profiles/${workspaceId}`);
}

export async function fetchOrchestratorHealth() {
  return request("/system/orchestrator-health");
}

export async function runOrchestrator() {
  return request("/system/orchestrator-run", { method: "POST" });
}

export async function createEmployee(data) {
  return request("/employees", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function fetchApprovals(statusFilter) {
  const suffix = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
  return request(`/tool-approvals${suffix}`);
}

export async function decideApproval(approvalId, decision, notes) {
  return request(`/approvals/${approvalId}`, {
    method: "POST",
    body: JSON.stringify({
      decision,
      notes,
    }),
  });
}

export async function fetchEmployeeToolExecutions(employeeId, statusFilter) {
  const suffix = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
  return request(`/employees/${employeeId}/tool-executions${suffix}`);
}

export async function retryExecution(executionId, reason) {
  return request(`/executions/${executionId}/retry`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function fetchAgentTasks(workspaceId) {
  const suffix = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
  return request(`/agent-tasks${suffix}`);
}

export async function controlAgentTask(taskId, action) {
  return request(`/agent-tasks/${taskId}/control`, {
    method: "POST",
    body: JSON.stringify({ action }),
  });
}
