import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function authHeaders() {
  const token = localStorage.getItem("onsai_access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...authHeaders(), ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const d = await res.json().catch(() => null);
    throw new Error(d?.detail || `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

export default function Settings() {
  const [settings, setSettings] = useState(null);
  const [members, setMembers] = useState([]);
  const [apiKeys, setApiKeys] = useState([]);
  const [workspaceName, setWorkspaceName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [industry, setIndustry] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("member");
  const [newKeyName, setNewKeyName] = useState("");
  const [newKeyValue, setNewKeyValue] = useState(null);
  const [saving, setSaving] = useState(false);
  const [inviting, setInviting] = useState(false);
  const [creatingKey, setCreatingKey] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    loadAll();
  }, []);

  async function loadAll() {
    try {
      const [s, m, k] = await Promise.all([
        apiFetch("/api/settings"),
        apiFetch("/api/settings/members"),
        apiFetch("/api/settings/api-keys"),
      ]);
      setSettings(s);
      setWorkspaceName(s.workspace_name || "");
      setOrgName(s.org_name || "");
      setIndustry(s.industry || "");
      setMembers(m.members || []);
      setApiKeys(k.api_keys || []);
    } catch (e) {
      setError(e.message);
    }
  }

  async function saveWorkspace(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      await apiFetch("/api/settings/workspace", {
        method: "PATCH",
        body: JSON.stringify({ workspace_name: workspaceName, org_name: orgName, industry }),
      });
      setSuccess("Workspace updated.");
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  async function inviteMember(e) {
    e.preventDefault();
    setInviting(true);
    setError("");
    setSuccess("");
    try {
      await apiFetch("/api/settings/members/invite", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      });
      setInviteEmail("");
      setSuccess(`Invited ${inviteEmail}.`);
      const m = await apiFetch("/api/settings/members");
      setMembers(m.members || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setInviting(false);
    }
  }

  async function generateKey(e) {
    e.preventDefault();
    setCreatingKey(true);
    setError("");
    setNewKeyValue(null);
    try {
      const res = await apiFetch("/api/settings/api-keys", {
        method: "POST",
        body: JSON.stringify(newKeyName),
      });
      setNewKeyValue(res.key);
      setNewKeyName("");
      const k = await apiFetch("/api/settings/api-keys");
      setApiKeys(k.api_keys || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setCreatingKey(false);
    }
  }

  async function revokeKey(id) {
    try {
      await apiFetch(`/api/settings/api-keys/${id}`, { method: "DELETE" });
      setApiKeys((prev) => prev.map((k) => (k.id === id ? { ...k, revoked: true } : k)));
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <section className="stackLarge">
      <h2>Settings</h2>

      {error && <p style={{ color: "red" }}>{error}</p>}
      {success && <p style={{ color: "green" }}>{success}</p>}

      {/* Workspace */}
      <article className="card">
        <h3>Workspace</h3>
        <form onSubmit={saveWorkspace} style={{ display: "flex", flexDirection: "column", gap: 10, maxWidth: 400 }}>
          <label>
            Company name
            <input value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder="Company name" />
          </label>
          <label>
            Workspace name
            <input value={workspaceName} onChange={(e) => setWorkspaceName(e.target.value)} placeholder="Workspace name" />
          </label>
          <label>
            Industry
            <input value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="Technology, Finance…" />
          </label>
          <button type="submit" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
        </form>
      </article>

      {/* Members */}
      <article className="card">
        <h3>Team Members</h3>
        <table style={{ width: "100%", borderCollapse: "collapse", marginBottom: 16 }}>
          <thead>
            <tr>
              <th style={{ textAlign: "left" }}>Email</th>
              <th style={{ textAlign: "left" }}>Name</th>
              <th style={{ textAlign: "left" }}>Role</th>
              <th style={{ textAlign: "left" }}>Joined</th>
            </tr>
          </thead>
          <tbody>
            {members.map((m) => (
              <tr key={m.id}>
                <td>{m.email}</td>
                <td>{m.full_name || "—"}</td>
                <td>{m.role}</td>
                <td>{m.joined_at ? new Date(m.joined_at).toLocaleDateString() : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <form onSubmit={inviteMember} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input
            type="email"
            placeholder="Email to invite"
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
            required
          />
          <select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
            <option value="member">Member</option>
            <option value="admin">Admin</option>
            <option value="viewer">Viewer</option>
          </select>
          <button type="submit" disabled={inviting}>{inviting ? "Inviting…" : "Invite"}</button>
        </form>
      </article>

      {/* API Keys */}
      <article className="card">
        <h3>API Keys</h3>
        {newKeyValue && (
          <div style={{ background: "#f0fff4", padding: 12, borderRadius: 6, marginBottom: 12 }}>
            <strong>Copy this key now — it won't be shown again:</strong>
            <br />
            <code style={{ wordBreak: "break-all" }}>{newKeyValue}</code>
          </div>
        )}
        <table style={{ width: "100%", borderCollapse: "collapse", marginBottom: 16 }}>
          <thead>
            <tr>
              <th style={{ textAlign: "left" }}>Name</th>
              <th style={{ textAlign: "left" }}>Prefix</th>
              <th style={{ textAlign: "left" }}>Created</th>
              <th style={{ textAlign: "left" }}>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {apiKeys.map((k) => (
              <tr key={k.id}>
                <td>{k.name}</td>
                <td><code>{k.key_prefix}…</code></td>
                <td>{k.created_at ? new Date(k.created_at).toLocaleDateString() : "—"}</td>
                <td>{k.revoked ? "Revoked" : "Active"}</td>
                <td>
                  {!k.revoked && (
                    <button onClick={() => revokeKey(k.id)} style={{ fontSize: 12 }}>Revoke</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <form onSubmit={generateKey} style={{ display: "flex", gap: 8 }}>
          <input
            placeholder="Key name"
            value={newKeyName}
            onChange={(e) => setNewKeyName(e.target.value)}
            required
          />
          <button type="submit" disabled={creatingKey}>{creatingKey ? "Generating…" : "Generate Key"}</button>
        </form>
      </article>
    </section>
  );
}
