import { useState, useEffect } from "react";
import { FiTrendingUp, FiCheckCircle, FiAlertCircle, FiActivity, FiTool, FiClock } from "react-icons/fi";
import { BiBot } from "react-icons/bi";

export default function EmployeeStats({ employeeId, onLoad }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (employeeId) {
      loadStats();
    }
  }, [employeeId]);

  const loadStats = async () => {
    setLoading(true);
    try {
      const token = sessionStorage.getItem("session_token");
      if (!token) return;

      const res = await fetch(`http://localhost:8000/api/audit/employee-stats/${employeeId}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!res.ok) {
        console.error("Failed to load stats:", res.status);
        return;
      }

      const data = await res.json();
      console.log("📊 Loaded employee stats:", data);
      setStats(data);
      if (onLoad) onLoad(data);
    } catch (err) {
      console.error("❌ Failed to load stats:", err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="employee-stats loading">
        <BiBot size={32} style={{ opacity: 0.3 }} />
        <p>Loading stats...</p>
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="employee-stats empty">
        <BiBot size={32} style={{ opacity: 0.3 }} />
        <p>No stats available</p>
      </div>
    );
  }

  return (
    <div className="employee-stats">
      <div className="stats-header">
        <h3>
          <FiTrendingUp style={{ display: "inline", marginRight: "8px" }} />
          Employee Performance
        </h3>
      </div>

      {/* Quick Stats Cards */}
      <div className="stats-grid">
        {/* Total Actions */}
        <div className="stat-card">
          <div className="stat-icon">
            <FiActivity />
          </div>
          <div className="stat-content">
            <div className="stat-label">Total Actions</div>
            <div className="stat-value">{stats.total_actions}</div>
          </div>
        </div>

        {/* Success Rate */}
        <div className="stat-card">
          <div className="stat-icon success">
            <FiCheckCircle />
          </div>
          <div className="stat-content">
            <div className="stat-label">Success Rate</div>
            <div className="stat-value">{stats.success_rate}%</div>
          </div>
        </div>

        {/* Successful Actions */}
        <div className="stat-card">
          <div className="stat-icon success">
            <FiCheckCircle />
          </div>
          <div className="stat-content">
            <div className="stat-label">Successful</div>
            <div className="stat-value">{stats.successful_actions}</div>
          </div>
        </div>

        {/* Failed Actions */}
        <div className="stat-card">
          <div className="stat-icon failed">
            <FiAlertCircle />
          </div>
          <div className="stat-content">
            <div className="stat-label">Failed</div>
            <div className="stat-value">{stats.failed_actions}</div>
          </div>
        </div>

        {/* Last 24h */}
        <div className="stat-card">
          <div className="stat-icon">
            <FiClock />
          </div>
          <div className="stat-content">
            <div className="stat-label">Last 24 Hours</div>
            <div className="stat-value">{stats.actions_last_24h}</div>
          </div>
        </div>
      </div>

      {/* Tool Usage Breakdown */}
      {stats.tool_usage && Object.keys(stats.tool_usage).length > 0 && (
        <div className="stats-section">
          <h4>
            <FiTool style={{ display: "inline", marginRight: "6px" }} />
            Tool Usage
          </h4>
          <div className="tool-usage-list">
            {Object.entries(stats.tool_usage)
              .sort((a, b) => b[1].count - a[1].count)
              .slice(0, 10)
              .map(([tool, usage]) => (
                <div key={tool} className="tool-usage-item">
                  <div className="tool-info">
                    <div className="tool-name">{tool}</div>
                    <div className="tool-counts">
                      <span className="count-badge success">
                        <FiCheckCircle size={12} />
                        {usage.success}
                      </span>
                      {usage.failed > 0 && (
                        <span className="count-badge failed">
                          <FiAlertCircle size={12} />
                          {usage.failed}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="tool-total">{usage.count} calls</div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Action Types Breakdown */}
      {stats.action_types && Object.keys(stats.action_types).length > 0 && (
        <div className="stats-section">
          <h4>
            <BiBot style={{ display: "inline", marginRight: "6px" }} />
            Action Types
          </h4>
          <div className="action-types-list">
            {Object.entries(stats.action_types)
              .sort((a, b) => b[1].count - a[1].count)
              .map(([type, usage]) => (
                <div key={type} className="action-type-item">
                  <div className="action-type-name">{type}</div>
                  <div className="action-type-bar">
                    <div
                      className="action-type-fill success"
                      style={{
                        width: `${(usage.success / usage.count) * 100}%`,
                      }}
                    />
                    <div
                      className="action-type-fill failed"
                      style={{
                        width: `${(usage.failed / usage.count) * 100}%`,
                      }}
                    />
                  </div>
                  <div className="action-type-count">{usage.count}</div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Top Errors */}
      {stats.top_errors && stats.top_errors.length > 0 && (
        <div className="stats-section">
          <h4>
            <FiAlertCircle style={{ display: "inline", marginRight: "6px" }} />
            Top Errors
          </h4>
          <div className="top-errors-list">
            {stats.top_errors.map((err, idx) => (
              <div key={idx} className="error-item">
                <div className="error-message">{err.error}</div>
                <div className="error-count">{err.count}x</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
