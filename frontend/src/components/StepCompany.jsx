import { useState } from "react";

export default function StepCompany({ data, setData, next }) {
  const [members, setMembers] = useState(data.members || []);
  const [form, setForm] = useState({ name: "", email: "", role: "" });
  const [accessType, setAccessType] = useState(data.accessType || "all");
  const [allowedUsers, setAllowedUsers] = useState(data.allowedUsers || []);

  const addMember = () => {
    if (!form.name || !form.email) {
      alert("Please enter name and email");
      return;
    }

    if (members.some(m => m.email === form.email)) {
      alert("Email already exists");
      return;
    }

    const updated = [...members, { ...form, id: Date.now() }];
    setMembers(updated);
    setData({ ...data, members: updated });
    setForm({ name: "", email: "", role: "" });
  };

  const removeMember = (id) => {
    const updated = members.filter(m => m.id !== id);
    setMembers(updated);
    setData({ ...data, members: updated });
    
    const updatedAllowed = allowedUsers.filter(email => 
      updated.some(m => m.email === email)
    );
    setAllowedUsers(updatedAllowed);
    setData({ ...data, allowedUsers: updatedAllowed });
  };

  const toggleUserAccess = (email) => {
    const updated = allowedUsers.includes(email)
      ? allowedUsers.filter((e) => e !== email)
      : [...allowedUsers, email];

    setAllowedUsers(updated);
    setData({ ...data, allowedUsers: updated, accessType });
  };

  const handleAccessTypeChange = (type) => {
    setAccessType(type);
    setData({ ...data, accessType: type, allowedUsers: type === "all" ? [] : allowedUsers });
  };

  const handleNext = () => {
    if (!data.company) {
      alert("Please enter company name");
      return;
    }
    
    if (members.length === 0) {
      alert("Please add at least one team member");
      return;
    }

    if (accessType === "selected" && allowedUsers.length === 0) {
      alert("Please select at least one user for AI access");
      return;
    }

    next();
  };

  return (
    <div className="card">
      <h2>Workspace Setup</h2>
      <p>Configure your company workspace and team access.</p>

      <div className="form-group">
        <label className="form-label">Company Name</label>
        <input
          className="input"
          placeholder="Enter company name"
          value={data.company || ""}
          onChange={(e) => setData({ ...data, company: e.target.value })}
        />
      </div>

      <div className="form-group">
        <label className="form-label">Industry</label>
        <input
          className="input"
          placeholder="e.g. Technology, Healthcare, Finance"
          value={data.industry || ""}
          onChange={(e) => setData({ ...data, industry: e.target.value })}
        />
      </div>

      <div style={{ marginTop: "40px", marginBottom: "20px" }}>
        <h3 style={{ fontSize: "18px", marginBottom: "10px" }}>Add Team Members</h3>
        <p style={{ color: "#b0b5c0", fontSize: "14px", marginBottom: "20px" }}>
          Add human employees who are part of your workspace
        </p>

        <div style={{ display: "grid", gridTemplateColumns: "2fr 2fr 1.5fr auto", gap: "10px", marginBottom: "15px" }}>
          <input
            className="input"
            placeholder="Name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            style={{ margin: 0 }}
          />
          <input
            className="input"
            placeholder="Email"
            type="email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            style={{ margin: 0 }}
          />
          <input
            className="input"
            placeholder="Role"
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
            style={{ margin: 0 }}
          />
          <button 
            className="button button-secondary" 
            onClick={addMember}
            style={{ margin: 0, whiteSpace: "nowrap" }}
          >
            + Add
          </button>
        </div>

        {members.length > 0 && (
          <div style={{ marginTop: "15px", background: "#1f2330", borderRadius: "8px", padding: "15px" }}>
            {members.map((m) => (
              <div 
                key={m.id} 
                style={{ 
                  display: "flex", 
                  justifyContent: "space-between", 
                  alignItems: "center",
                  padding: "10px 0",
                  borderBottom: members[members.length - 1].id !== m.id ? "1px solid #2a2f3a" : "none"
                }}
              >
                <div style={{ flex: 1 }}>
                  <div style={{ color: "#ffffff", fontWeight: "500", marginBottom: "4px" }}>
                    {m.name}
                  </div>
                  <div style={{ color: "#777", fontSize: "13px" }}>
                    {m.email} {m.role && `• ${m.role}`}
                  </div>
                </div>
                <button
                  onClick={() => removeMember(m.id)}
                  style={{
                    background: "transparent",
                    border: "none",
                    color: "#ef4444",
                    cursor: "pointer",
                    fontSize: "14px"
                  }}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={{ marginTop: "40px" }}>
        <h3 style={{ fontSize: "18px", marginBottom: "10px" }}>AI Access Control</h3>
        <p style={{ color: "#b0b5c0", fontSize: "14px", marginBottom: "20px" }}>
          Define who can interact with this AI employee
        </p>

        <div style={{ marginBottom: "20px" }}>
          <label style={{ display: "flex", alignItems: "center", marginBottom: "12px", cursor: "pointer" }}>
            <input
              type="radio"
              checked={accessType === "all"}
              onChange={() => handleAccessTypeChange("all")}
              style={{ marginRight: "10px", width: "18px", height: "18px", cursor: "pointer" }}
            />
            <span style={{ fontSize: "14px" }}>All team members can access this AI employee</span>
          </label>

          <label style={{ display: "flex", alignItems: "center", cursor: "pointer" }}>
            <input
              type="radio"
              checked={accessType === "selected"}
              onChange={() => handleAccessTypeChange("selected")}
              style={{ marginRight: "10px", width: "18px", height: "18px", cursor: "pointer" }}
            />
            <span style={{ fontSize: "14px" }}>Only selected users (restricted access)</span>
          </label>
        </div>

        {accessType === "selected" && members.length > 0 && (
          <div style={{ background: "#1f2330", borderRadius: "8px", padding: "15px" }}>
            {members.map((m) => (
              <label 
                key={m.id} 
                style={{ 
                  display: "flex", 
                  alignItems: "center", 
                  padding: "10px 0",
                  cursor: "pointer",
                  borderBottom: members[members.length - 1].id !== m.id ? "1px solid #2a2f3a" : "none"
                }}
              >
                <input
                  type="checkbox"
                  checked={allowedUsers.includes(m.email)}
                  onChange={() => toggleUserAccess(m.email)}
                  style={{ marginRight: "12px", width: "18px", height: "18px", cursor: "pointer" }}
                />
                <div>
                  <div style={{ color: "#ffffff", fontSize: "14px" }}>{m.name}</div>
                  <div style={{ color: "#777", fontSize: "12px" }}>{m.email}</div>
                </div>
              </label>
            ))}
          </div>
        )}

        {accessType === "selected" && members.length === 0 && (
          <p style={{ color: "#777", fontSize: "14px", fontStyle: "italic" }}>
            Add team members first to configure access control
          </p>
        )}
      </div>

      <div className="button-group">
        <button className="button button-primary" onClick={handleNext}>
          Next
        </button>
      </div>
    </div>
  );
}
