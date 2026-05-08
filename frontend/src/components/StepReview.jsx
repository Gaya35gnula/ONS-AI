import { useState } from "react";

export default function StepReview({ data, back, onSave }) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    setError("");

    try {
      if (onSave) {
        await onSave(data);
      }
      setSuccess(true);
    } catch (err) {
      setError(err.message || "Failed to save employee");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="card">
      <h2>Review & Confirm</h2>
      <p>Review your AI employee configuration before saving.</p>

      {error && <div className="error-message">{error}</div>}
      {success && (
        <div className="success-message">
          AI employee created successfully! Redirecting...
        </div>
      )}

      <div className="review-section">
        <h3>Company Information</h3>
        <div className="review-item">
          <span className="review-label">Company</span>
          <span className="review-value">{data.company || "—"}</span>
        </div>
        {data.industry && (
          <div className="review-item">
            <span className="review-label">Industry</span>
            <span className="review-value">{data.industry}</span>
          </div>
        )}
      </div>

      <div className="review-section">
        <h3>Team Members</h3>
        {data.members && data.members.length > 0 ? (
          <div style={{ marginTop: "10px" }}>
            {data.members.map((member, idx) => (
              <div key={idx} style={{ 
                padding: "10px", 
                background: "#1f2330", 
                borderRadius: "6px", 
                marginBottom: "8px" 
              }}>
                <div style={{ color: "#ffffff", fontWeight: "500" }}>{member.name}</div>
                <div style={{ color: "#777", fontSize: "13px" }}>
                  {member.email} {member.role && `• ${member.role}`}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="review-item">
            <span className="review-value">No team members added</span>
          </div>
        )}
      </div>

      <div className="review-section">
        <h3>AI Access Control</h3>
        <div className="review-item">
          <span className="review-label">Access Type</span>
          <span className="review-value">
            {data.accessType === "all" ? "All team members" : "Selected users only"}
          </span>
        </div>
        {data.accessType === "selected" && data.allowedUsers && data.allowedUsers.length > 0 && (
          <div className="review-item">
            <span className="review-label">Allowed Users</span>
            <span className="review-value">
              {data.allowedUsers.map(email => {
                const member = data.members?.find(m => m.email === email);
                return member?.name || email;
              }).join(", ")}
            </span>
          </div>
        )}
      </div>

      <div className="review-section">
        <h3>Employee Configuration</h3>
        <div className="review-item">
          <span className="review-label">Name</span>
          <span className="review-value">{data.employee || "—"}</span>
        </div>
        <div className="review-item">
          <span className="review-label">Role</span>
          <span className="review-value">{data.role || "—"}</span>
        </div>
        <div className="review-item">
          <span className="review-label">Goal</span>
          <span className="review-value">{data.goal || "—"}</span>
        </div>
        {data.style && (
          <div className="review-item">
            <span className="review-label">Style</span>
            <span className="review-value">{data.style}</span>
          </div>
        )}
      </div>

      <div className="review-section">
        <h3>Tools & Integration</h3>
        {data.tools && data.tools.length > 0 ? (
          data.tools.map(tool => (
            <div key={tool} className="review-item" style={{ marginBottom: "15px", paddingBottom: "15px", borderBottom: "1px solid #2a2f3a" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
                <span className="review-label" style={{ textTransform: "capitalize", fontWeight: "600" }}>
                  {tool.replace(/-/g, " ")}
                </span>
                <span style={{ fontSize: "11px", padding: "3px 8px", background: "#10b981", color: "white", borderRadius: "12px" }}>
                  Connected
                </span>
              </div>
              {data.toolTypes?.[tool] && data.toolTypes[tool].length > 0 && (
                <div style={{ fontSize: "13px", color: "#b0b5c0", paddingLeft: "0" }}>
                  <strong>Capabilities:</strong> {data.toolTypes[tool].join(", ")}
                </div>
              )}
            </div>
          ))
        ) : data.customTool?.name ? (
          <div>
            <div className="review-item" style={{ marginBottom: "15px", paddingBottom: "15px", borderBottom: "1px solid #2a2f3a" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
                <span className="review-label" style={{ fontWeight: "600" }}>
                  {data.customTool.name}
                </span>
                <span style={{ fontSize: "11px", padding: "3px 8px", background: "#ff2e2e", color: "white", borderRadius: "12px" }}>
                  Custom Training
                </span>
              </div>
              {data.customTool.apiEndpoint && (
                <div style={{ fontSize: "13px", color: "#b0b5c0", marginTop: "6px" }}>
                  <strong>API:</strong> {data.customTool.apiEndpoint}
                </div>
              )}
            </div>
            
            <div style={{ marginTop: "20px" }}>
              <h4 style={{ fontSize: "14px", color: "#d0d5dd", marginBottom: "10px" }}>Knowledge Documents ({data.customTool.documents?.length || 0})</h4>
              {data.customTool.documents && data.customTool.documents.length > 0 ? (
                <div style={{ fontSize: "13px", color: "#b0b5c0", paddingLeft: "10px" }}>
                  {data.customTool.documents.map((doc, i) => (
                    <div key={i}>📄 {doc.split('/').pop()}</div>
                  ))}
                </div>
              ) : (
                <p style={{ color: "#777", fontSize: "13px" }}>No documents uploaded</p>
              )}
            </div>

            <div style={{ marginTop: "20px" }}>
              <h4 style={{ fontSize: "14px", color: "#d0d5dd", marginBottom: "10px" }}>Behavior Instructions</h4>
              <div style={{ 
                fontSize: "13px", 
                color: "#b0b5c0", 
                background: "#14161f",
                padding: "12px",
                borderRadius: "6px",
                whiteSpace: "pre-wrap",
                lineHeight: "1.6"
              }}>
                {data.customTool.instructions || "No instructions provided"}
              </div>
            </div>
          </div>
        ) : (
          <p style={{ color: "#777" }}>No tools configured</p>
        )}
      </div>

      <div className="review-section">
        <h3>Permissions</h3>
        <div className="review-item">
          <span className="review-label">Access Level</span>
          <span className="review-value">
            {data.permissions
              ? Object.entries(data.permissions)
                  .filter(([_, value]) => value)
                  .map(([key]) => key.charAt(0).toUpperCase() + key.slice(1))
                  .join(", ")
              : "Read Only"}
          </span>
        </div>
        <div className="review-item">
          <span className="review-label">Approval Required</span>
          <span className="review-value">{data.requireApproval ? "Yes" : "No"}</span>
        </div>
      </div>

      <div className="button-group">
        <button className="button button-secondary" onClick={back} disabled={saving}>
          Back
        </button>
        <button
          className="button button-primary"
          onClick={handleSave}
          disabled={saving || success}
        >
          {saving ? (
            <>
              <span className="loading-spinner"></span>
              Saving...
            </>
          ) : success ? (
            "Saved"
          ) : (
            "Save Employee"
          )}
        </button>
      </div>
    </div>
  );
}
