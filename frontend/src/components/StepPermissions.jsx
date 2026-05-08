import { useState } from "react";

export default function StepPermissions({ data, setData, next, back }) {
  const [permissions, setPermissions] = useState(data.permissions || {
    read: true,
    write: false,
    delete: false,
    admin: false
  });

  const handlePermissionChange = (key, value) => {
    const updated = { ...permissions, [key]: value };
    setPermissions(updated);
    setData({ ...data, permissions: updated });
  };

  const permissionOptions = [
    {
      key: "read",
      label: "Read Access",
      description: "Employee can view and read data from connected tools"
    },
    {
      key: "write",
      label: "Write Access",
      description: "Employee can create and update content in connected tools"
    },
    {
      key: "delete",
      label: "Delete Access",
      description: "Employee can delete or archive content (use with caution)"
    },
    {
      key: "admin",
      label: "Admin Access",
      description: "Employee can modify settings and configurations (requires approval)"
    }
  ];

  return (
    <div className="card">
      <h2>Permissions & Access Control</h2>
      <p>Define what actions this AI employee can perform across connected tools.</p>

      <div className="checkbox-group">
        {permissionOptions.map((option) => (
          <label key={option.key} className="checkbox-item">
            <input
              type="checkbox"
              checked={permissions[option.key] || false}
              onChange={(e) => handlePermissionChange(option.key, e.target.checked)}
            />
            <div className="checkbox-label">
              <div>{option.label}</div>
              <div className="checkbox-description">{option.description}</div>
            </div>
          </label>
        ))}
      </div>

      <div className="form-group" style={{ marginTop: "30px" }}>
        <label className="checkbox-item">
          <input
            type="checkbox"
            checked={data.requireApproval || false}
            onChange={(e) => setData({ ...data, requireApproval: e.target.checked })}
          />
          <div className="checkbox-label">
            <div>Require Human Approval</div>
            <div className="checkbox-description">
              All actions must be reviewed and approved by a human before execution
            </div>
          </div>
        </label>
      </div>

      <div className="button-group">
        <button className="button button-secondary" onClick={back}>
          Back
        </button>
        <button className="button button-primary" onClick={next}>
          Next
        </button>
      </div>
    </div>
  );
}
