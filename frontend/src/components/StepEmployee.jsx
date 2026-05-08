export default function StepEmployee({ data, setData, next, back }) {
  const handleNext = () => {
    if (!data.employee || !data.role || !data.goal) {
      alert("Please fill in all required fields");
      return;
    }
    next();
  };

  return (
    <div className="card">
      <h2>Employee Configuration</h2>
      <p>Define the AI employee's identity, role, and primary objective.</p>

      <div className="form-group">
        <label className="form-label">Employee Name</label>
        <input
          className="input"
          placeholder="e.g. Sales Assistant, Support Agent"
          value={data.employee || ""}
          onChange={(e) => setData({ ...data, employee: e.target.value })}
        />
      </div>

      <div className="form-group">
        <label className="form-label">Role</label>
        <input
          className="input"
          placeholder="e.g. Customer Support, Project Manager"
          value={data.role || ""}
          onChange={(e) => setData({ ...data, role: e.target.value })}
        />
      </div>

      <div className="form-group">
        <label className="form-label">Primary Goal</label>
        <textarea
          className="textarea"
          placeholder="Describe what this AI employee should accomplish. Be specific about tasks, responsibilities, and expected outcomes."
          value={data.goal || ""}
          onChange={(e) => setData({ ...data, goal: e.target.value })}
        />
      </div>

      <div className="form-group">
        <label className="form-label">Communication Style (Optional)</label>
        <input
          className="input"
          placeholder="e.g. Professional, Friendly, Concise"
          value={data.style || ""}
          onChange={(e) => setData({ ...data, style: e.target.value })}
        />
      </div>

      <div className="button-group">
        <button className="button button-secondary" onClick={back}>
          Back
        </button>
        <button className="button button-primary" onClick={handleNext}>
          Next
        </button>
      </div>
    </div>
  );
}
