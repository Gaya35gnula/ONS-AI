import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import "../styles/auth.css";
import { saveSessionToken, saveWorkspaceId } from "../services/session";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const INDUSTRIES = [
  "Technology", "Finance", "Healthcare", "Retail", "Education",
  "Marketing", "Legal", "Manufacturing", "Real Estate", "Other",
];

const EMPLOYEE_RANGES = [
  { label: "1–10", value: 5 },
  { label: "11–50", value: 30 },
  { label: "51–200", value: 100 },
  { label: "201–500", value: 350 },
  { label: "500+", value: 500 },
];

export default function Signup() {
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [orgName, setOrgName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [industry, setIndustry] = useState("");
  const [employeeCount, setEmployeeCount] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSignup = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const res = await fetch(`${API_URL}/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          password,
          org_name: orgName || "My Organization",
          full_name: fullName || undefined,
          workspace_name: workspaceName || undefined,
          industry: industry || undefined,
          employee_count: employeeCount ? Number(employeeCount) : undefined,
        }),
      });

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(data?.detail || "Signup failed");
        return;
      }

      saveSessionToken(data?.access_token);
      saveWorkspaceId(data?.workspace_id);
      navigate("/dashboard");
    } catch (err) {
      console.error("Signup error:", err);
      setError("Cannot connect to server. Please check your connection.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1 className="auth-logo">ONS AI</h1>
        <h2>Create your workspace</h2>

        <form className="auth-form" onSubmit={handleSignup}>
          <input
            placeholder="Full name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />

          <input
            type="email"
            placeholder="Work email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />

          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />

          <input
            placeholder="Company name"
            value={orgName}
            onChange={(e) => setOrgName(e.target.value)}
            required
          />

          <input
            placeholder="Workspace name (e.g. Engineering)"
            value={workspaceName}
            onChange={(e) => setWorkspaceName(e.target.value)}
          />

          <select
            value={industry}
            onChange={(e) => setIndustry(e.target.value)}
          >
            <option value="">Select industry</option>
            {INDUSTRIES.map((i) => (
              <option key={i} value={i}>{i}</option>
            ))}
          </select>

          <select
            value={employeeCount}
            onChange={(e) => setEmployeeCount(e.target.value)}
          >
            <option value="">Number of employees</option>
            {EMPLOYEE_RANGES.map((r) => (
              <option key={r.value} value={r.value}>{r.label}</option>
            ))}
          </select>

          <button className="auth-btn" type="submit" disabled={loading}>
            {loading ? "Creating account..." : "Create Account"}
          </button>
        </form>

        {error ? <p className="auth-error">{error}</p> : null}

        <p className="auth-footer">
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
