import { useParams, useNavigate } from "react-router-dom";
import { useState, useEffect } from "react";
import { FiTool, FiCheckCircle, FiAlertCircle, FiBook, FiActivity } from "react-icons/fi";
import { BiBot } from "react-icons/bi";

import { getSessionToken } from "../services/session";
import ExecutionGraph from "../components/ExecutionGraph";
import EmployeeStats from "../components/EmployeeStats";
import LiveExecutionGraph from "../components/LiveExecutionGraph";
import useAgentStream from "../hooks/useAgentStream";
import "../styles/workspace.css";
import "../styles/execution-graph.css";
import "../styles/employee-stats.css";
import "../styles/live-execution-graph.css";

export default function EmployeeWorkspace() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [employee, setEmployee] = useState(null);
  const [connections, setConnections] = useState({});
  const [employeeTools, setEmployeeTools] = useState([]);
  const [knowledgeSources, setKnowledgeSources] = useState([]);
  const [messages, setMessages] = useState([]);
  const [entities, setEntities] = useState({});  // 🧠 Known entities from conversation
  const [activity, setActivity] = useState([]);  // 📊 Activity feed (audit logs)
  const [graphData, setGraphData] = useState(null);  // 📊 Execution graph data
  const [activeView, setActiveView] = useState("live");  // 📊 Active view: live, graph, or stats
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [steps, setSteps] = useState([]);

  // 🔴 LIVE STREAM: WebSocket connection for real-time execution
  const { events: liveEvents, clearEvents } = useAgentStream(id);

  useEffect(() => {
    // Check if user is logged in
    const token = getSessionToken();
    console.log("🔥 Session token:", token ? "EXISTS" : "MISSING");
    
    if (!token) {
      console.error("❌ No session token found, redirecting to login");
      navigate("/login");
      return;
    }
    
    loadData();
  }, [id]);

  // 🗨️ Load conversation history when employee loads
  useEffect(() => {
    if (employee && employee.id && !employee.error) {
      loadConversationHistory();
      loadActivity();  // 📊 Also load activity feed
      loadGraphData();  // 📊 Also load execution graph
    }
  }, [employee?.id]);

  async function loadConversationHistory() {
    const token = getSessionToken();
    if (!token) return;

    try {
      console.log("🗨️ Loading conversation history for employee:", id);
      const res = await fetch(`http://localhost:8000/api/agent/conversations?employee_id=${id}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!res.ok) {
        console.error("Failed to load conversation history:", res.status);
        return;
      }

      const data = await res.json();
      console.log("🗨️ Loaded conversation history:", data.count, "messages");

      // Convert to UI message format
      const historicalMessages = data.conversations.map(conv => ({
        role: conv.role,
        content: conv.content,
        tool: conv.tool_name || null,
        confidence: conv.confidence || null,
        reasoning: "",
        steps: [],
        multi_step: conv.metadata?.multi_step || false,
        tool_result: conv.metadata?.tool_result || null,
        requires_approval: conv.metadata?.requires_approval || false,
        approval_id: conv.metadata?.approval_id || null,
        risk_level: conv.metadata?.risk_level || null,
      }));

      setMessages(historicalMessages);
      
      // 🧠 ENTITY EXTRACTION: Extract entities from conversation history
      const extractedEntities = {};
      data.conversations.forEach(conv => {
        const meta = conv.metadata || {};
        
        // Extract Jira entities
        if (meta.issue_key) extractedEntities.last_issue = meta.issue_key;
        if (meta.project) extractedEntities.last_issue_project = meta.project;
        
        // Extract user entities
        if (meta.user) extractedEntities.last_user = meta.user;
        if (meta.assignee) extractedEntities.last_assignee = meta.assignee;
        
        // Extract Confluence entities
        if (meta.page_id) extractedEntities.last_page = meta.page_id;
        if (meta.page_title) extractedEntities.last_page_title = meta.page_title;
        
        // Extract Slack entities
        if (meta.channel_id) extractedEntities.last_channel = meta.channel_id;
        
        // Extract tool info
        if (meta.tool) extractedEntities.last_tool = meta.tool;
      });
      
      setEntities(extractedEntities);
      console.log("🧠 Extracted entities:", extractedEntities);
    } catch (err) {
      console.error("❌ Failed to load conversation history:", err);
    }
  }

  async function loadData() {
    const token = getSessionToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};

    try {
      // Load employee data
      console.log("🔥 Loading employee:", id);
      const empRes = await fetch(`http://localhost:8000/employees/${id}`, { headers });
      console.log("🔥 Employee response status:", empRes.status);
      
      if (!empRes.ok) {
        console.error("Employee fetch failed:", empRes.status, empRes.statusText);
        setEmployee({ error: true, message: `Failed to load employee: ${empRes.statusText}` });
        return;
      }
      
      const empData = await empRes.json();
      console.log("🔥 Employee data:", empData);
      setEmployee(empData);

      // Load connections (workspace-level) and employee tools
      await loadConnections();
      await loadEmployeeTools(empData.id);

      // Load knowledge sources
      const knowledgeRes = await fetch("http://localhost:8000/api/knowledge/sources", { headers });
      const knowledgeData = await knowledgeRes.json();
      setKnowledgeSources(Array.isArray(knowledgeData) ? knowledgeData : []);
    } catch (err) {
      console.error("❌ Failed to load workspace data:", err);
      setEmployee({ error: true, message: err.message || "Failed to load employee" });
    }
  }

  async function loadConnections() {
    const token = getSessionToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};

    try {
      const connRes = await fetch("http://localhost:8000/api/nango/connections", { headers });
      const connData = await connRes.json();
      setConnections(connData.connections || {});
    } catch (err) {
      console.error("Failed to load connections:", err);
    }
  }

  async function loadEmployeeTools(empId) {
    const token = getSessionToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};

    try {
      const res = await fetch(`http://localhost:8000/employees/${empId}/tools`, { headers });
      if (res.ok) {
        const data = await res.json();
        setEmployeeTools(data.tools || []);
      }
    } catch (err) {
      console.error("Failed to load employee tools:", err);
    }
  }

  // 📊 Load activity logs (audit trail)
  async function loadActivity() {
    const token = getSessionToken();
    if (!token || !employee?.id) return;

    try {
      console.log("📊 Loading activity for employee:", id);
      const res = await fetch(`http://localhost:8000/api/audit/activity/${id}?limit=20`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!res.ok) {
        console.error("Failed to load activity:", res.status);
        return;
      }

      const data = await res.json();
      console.log("📊 Loaded activity:", data.count, "entries");
      setActivity(data.activity || []);
    } catch (err) {
      console.error("❌ Failed to load activity:", err);
    }
  }

  // 📊 Load execution graph data
  async function loadGraphData() {
    const token = getSessionToken();
    if (!token || !id) return;

    try {
      console.log("📊 Loading execution graph for employee:", id);
      const res = await fetch(`http://localhost:8000/api/audit/graph/${id}?limit=10`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!res.ok) {
        console.error("Failed to load graph data:", res.status);
        return;
      }

      const data = await res.json();
      console.log("📊 Loaded graph data:", data.count, "nodes");
      setGraphData(data);
    } catch (err) {
      console.error("❌ Failed to load graph data:", err);
    }
  }

  const sendMessage = async () => {
    if (!input.trim()) return;

    // 🔴 Clear live events for new execution
    clearEvents();

    const userMsg = { role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    setSteps([]);

    try {
      const token = getSessionToken();
      const res = await fetch("http://localhost:8000/api/agent/execute", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          query: input,
          employee_id: id,
        }),
      });

      const data = await res.json();

      // 🔥 LIVE STEPS - animate them in one by one
      if (data.steps && Array.isArray(data.steps)) {
        for (let step of data.steps) {
          await new Promise((r) => setTimeout(r, 400));
          setSteps((prev) => [...prev, step]);
        }
      }

      // Clear steps after animation
      await new Promise((r) => setTimeout(r, 500));
      setSteps([]);

      // 🔥 TOOL EXECUTION MESSAGE (if tool was used)
      if (data.tool) {
        const toolMsg = {
          role: "tool",
          content: `${data.tool}`,
          confidence: data.confidence || 0,
        };
        setMessages((prev) => [...prev, toolMsg]);
        
        // Small delay before showing result
        await new Promise((r) => setTimeout(r, 300));
      }

      // 🔥 FINAL AI RESPONSE
      const aiMsg = {
        role: "ai",
        content: data.result || data.answer || "Task completed",
        error: data.error || null,
        confidence: data.confidence || 0,  // Store confidence for display
        multi_step: data.multi_step || false,  // Multi-step execution flag
        tool_result: data.tool_result || null,  // Array of step results
        requires_approval: data.requires_approval || false,  // Approval required flag
        approval_id: data.approval_id || null,  // Approval ID
        risk_level: data.risk_level || null,  // Risk level
      };

      setMessages((prev) => [...prev, aiMsg]);
      
      // 📊 Refresh activity feed and graph after action
      setTimeout(() => {
        loadActivity();
        loadGraphData();
      }, 500);
    } catch (err) {
      const errorMsg = {
        role: "ai",
        content: `Error: ${err.message || "Failed to process request"}`,
        error: true,
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };
  
  // 🔒 APPROVAL HANDLERS
  const handleApprove = async (approvalId) => {
    const token = getSessionToken();
    if (!token) return;
    
    try {
      console.log("✅ Approving action:", approvalId);
      
      // Approve
      const approveRes = await fetch(`http://localhost:8000/api/approvals/${approvalId}/approve`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      
      if (!approveRes.ok) {
        console.error("Failed to approve action:", approveRes.status);
        return;
      }
      
      // Execute approved action
      const executeRes = await fetch(`http://localhost:8000/api/approvals/${approvalId}/execute`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      
      if (!executeRes.ok) {
        console.error("Failed to execute approved action:", executeRes.status);
        return;
      }
      
      const result = await executeRes.json();
      console.log("✅ Action executed:", result);
      
      // Add success message
      const successMsg = {
        role: "ai",
        content: result.success 
          ? `✅ Action executed successfully${result.summary ? `: ${result.summary}` : ''}`
          : `❌ Execution failed: ${result.error}`,
      };
      setMessages((prev) => [...prev, successMsg]);
      
      // Reload conversation history
      await loadConversationHistory();
      
      // 📊 Refresh activity feed and graph
      loadActivity();
      loadGraphData();
      
    } catch (err) {
      console.error("❌ Failed to approve/execute action:", err);
    }
  };
  
  const handleReject = async (approvalId) => {
    const token = getSessionToken();
    if (!token) return;
    
    try {
      console.log("❌ Rejecting action:", approvalId);
      
      const res = await fetch(`http://localhost:8000/api/approvals/${approvalId}/reject`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          reason: "User rejected action",
        }),
      });
      
      if (!res.ok) {
        console.error("Failed to reject action:", res.status);
        return;
      }
      
      console.log("❌ Action rejected");
      
      // Add rejection message
      const rejectionMsg = {
        role: "ai",
        content: "❌ Action rejected by user",
      };
      setMessages((prev) => [...prev, rejectionMsg]);
      
      // Reload conversation history
      await loadConversationHistory();
      
      // 📊 Refresh activity feed and graph
      loadActivity();
      loadGraphData();
      
    } catch (err) {
      console.error("❌ Failed to reject action:", err);
    }
  };

  if (!employee) {
    return <div className="workspace-loading">Loading employee...</div>;
  }

  if (employee.error) {
    return (
      <div className="workspace-loading" style={{ color: "#ff6b6b" }}>
        ⚠️ Error: {employee.message}
        <br />
        <button onClick={() => window.location.reload()} style={{ marginTop: "20px", padding: "10px 20px" }}>
          Retry
        </button>
      </div>
    );
  }

  // Employee-assigned tools (not workspace connections)
  const assignedToolCount = employeeTools.length;

  return (
    <div className="workspace">
      <div className="left-panel">
        <h2>
          <BiBot style={{ display: "inline", marginRight: "8px" }} />
          {employee.name}
        </h2>
        <div className="role-badge">{employee.role}</div>

        <div className="section">
          <h4>
            <FiTool style={{ display: "inline", marginRight: "6px" }} />
            Tools
          </h4>
          {assignedToolCount > 0 ? (
            <>
              {employeeTools.map((tool) => (
                <div key={tool.id || tool.name} className="tool-item">
                  <div className="tool-info">
                    <span className="tool-name">{tool.name}</span>
                    <FiCheckCircle className="tool-status connected" />
                  </div>
                </div>
              ))}
              <button className="tool-manage-btn" onClick={() => navigate("/tools")}>
                Manage Tools
              </button>
            </>
          ) : (
            <div className="empty-state-action">
              <p className="empty-state">No tools assigned</p>
              <button className="tool-connect-btn" onClick={() => navigate("/tools")}>
                Assign Tools
              </button>
            </div>
          )}
        </div>

        <div className="section">
          <h4>
            <FiBook style={{ display: "inline", marginRight: "6px" }} />
            Knowledge
          </h4>
          {knowledgeSources.length > 0 ? (
            <p className="knowledge-count">
              {knowledgeSources.length} document{knowledgeSources.length !== 1 ? "s" : ""} uploaded
            </p>
          ) : (
            <p className="empty-state">No documents yet</p>
          )}
        </div>

        {/* 🧠 ENTITY MEMORY - Show what AI remembers */}
        {Object.keys(entities).length > 0 && (
          <div className="section">
            <h4>
              🧠 Context Memory
            </h4>
            <div className="memory-box">
              {entities.last_issue && (
                <div className="entity-item">
                  <span className="entity-label">Last Issue:</span>
                  <span className="entity-value">{entities.last_issue}</span>
                </div>
              )}
              {entities.last_page_title && (
                <div className="entity-item">
                  <span className="entity-label">Last Page:</span>
                  <span className="entity-value">{entities.last_page_title}</span>
                </div>
              )}
              {entities.last_channel && (
                <div className="entity-item">
                  <span className="entity-label">Last Channel:</span>
                  <span className="entity-value">{entities.last_channel}</span>
                </div>
              )}
              {entities.last_user && (
                <div className="entity-item">
                  <span className="entity-label">Last User:</span>
                  <span className="entity-value">{entities.last_user}</span>
                </div>
              )}
              {entities.last_tool && (
                <div className="entity-item">
                  <span className="entity-label">Last Action:</span>
                  <span className="entity-value">{entities.last_tool}</span>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="section">
          <h4>
            <FiActivity style={{ display: "inline", marginRight: "6px" }} />
            Status
          </h4>
          <div className="status-indicator">
            <span className={`status-dot ${employee.status}`}></span>
            {employee.status}
          </div>
        </div>

        {/* 📊 ACTIVITY FEED - Audit trail of recent actions */}
        <div className="section">
          <h4>
            <FiActivity style={{ display: "inline", marginRight: "6px" }} />
            Recent Activity
          </h4>
          <div className="activity-feed">
            {activity.length === 0 ? (
              <p className="empty-state">No activity yet</p>
            ) : (
              activity.slice(0, 10).map((log, idx) => (
                <div key={log.id || idx} className="activity-item">
                  <div className="activity-icon">
                    {log.status === "success" ? (
                      <FiCheckCircle className="activity-status success" />
                    ) : (
                      <FiAlertCircle className="activity-status error" />
                    )}
                  </div>
                  <div className="activity-details">
                    <div className="activity-type">
                      <strong>{log.action_type}</strong>
                      {log.tool_name && <span> • {log.tool_name}</span>}
                    </div>
                    <div className="activity-action">
                      {log.action_name || "Action executed"}
                    </div>
                    <div className="activity-time">
                      {new Date(log.created_at).toLocaleString()}
                    </div>
                    {log.status === "failed" && log.error && (
                      <div className="activity-error">{log.error}</div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* 📊 EXECUTION GRAPH - Visual timeline of AI actions */}
        <div className="section graph-section">
          <div className="view-tabs">
            <button
              className={`view-tab ${activeView === "live" ? "active" : ""}`}
              onClick={() => setActiveView("live")}
            >
              🔴 Live Execution
            </button>
            <button
              className={`view-tab ${activeView === "graph" ? "active" : ""}`}
              onClick={() => setActiveView("graph")}
            >
              Execution History
            </button>
            <button
              className={`view-tab ${activeView === "stats" ? "active" : ""}`}
              onClick={() => setActiveView("stats")}
            >
              Performance Stats
            </button>
          </div>

          {activeView === "live" ? (
            <LiveExecutionGraph events={liveEvents} />
          ) : activeView === "graph" ? (
            <ExecutionGraph graphData={graphData} />
          ) : (
            <EmployeeStats employeeId={id} />
          )}
        </div>
      </div>

      <div className="chat-panel">
        <div className="messages">
          {messages.length === 0 && (
            <div className="welcome-message">
              <p>Ask {employee.name} to help you with tasks</p>
              <p className="hint">Try: "Search the knowledge base for API docs" or "Create a Jira ticket"</p>
            </div>
          )}

          {messages.map((m, i) => (
            <div key={i} className={`message ${m.role}`}>
              {/* 🔥 TOOL EXECUTION BADGE (for tool messages) */}
              {m.role === "tool" && (
                <div className="tool-badge-inline">
                  <FiTool style={{ display: "inline", marginRight: "4px" }} />
                  {m.content.replace(".", " → ")}
                  {m.confidence >= 0.7 && <FiCheckCircle style={{ display: "inline", marginLeft: "4px" }} />}
                </div>
              )}
              
              {/* 🔥 MESSAGE CONTENT (for user/ai messages) */}
              {m.role !== "tool" && (
                <div className="message-content">
                  {m.error && <span style={{ color: "#ff6b6b" }}>⚠️ </span>}
                  {m.content}
                  
                  {/* 🔥 CONFIDENCE INDICATOR */}
                  {m.confidence !== undefined && m.confidence > 0 && (
                    <div 
                      className="confidence-indicator" 
                      style={{
                        marginTop: "8px",
                        fontSize: "12px",
                        color: m.confidence >= 0.7 ? "#00ff88" : "#ff9900",
                        opacity: 0.8,
                        display: "flex",
                        alignItems: "center",
                        gap: "4px"
                      }}
                    >
                      {m.confidence >= 0.7 ? (
                        <FiCheckCircle style={{ display: "inline" }} />
                      ) : (
                        <FiAlertCircle style={{ display: "inline" }} />
                      )}
                      Confidence: {Math.round(m.confidence * 100)}%
                    </div>
                  )}
                  
                  {/* 🚀 MULTI-STEP EXECUTION DISPLAY */}
                  {m.multi_step && m.tool_result && Array.isArray(m.tool_result) && (
                    <div className="multi-step-execution">
                      <div className="plan-header">
                        📋 Multi-Step Execution ({m.tool_result.length} steps)
                      </div>
                      {m.tool_result.map((stepResult, idx) => (
                        <div key={idx} className="execution-step">
                          {stepResult.success !== false ? (
                            <FiCheckCircle className="step-icon success" />
                          ) : (
                            <FiAlertCircle className="step-icon error" />
                          )}
                          <span className="step-text">
                            Step {idx + 1}: {stepResult.description || stepResult.tool}
                            {stepResult.issue_key && ` → ${stepResult.issue_key}`}
                            {stepResult.page_id && ` → Page ${stepResult.page_id}`}
                            {stepResult.channel_id && ` → Channel ${stepResult.channel_id}`}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                  
                  {/* 🔒 APPROVAL REQUEST DISPLAY */}
                  {m.requires_approval && m.approval_id && (
                    <div className="approval-box">
                      <div className="approval-header">
                        ⚠️ This action requires approval ({m.risk_level} risk)
                      </div>
                      <div className="approval-buttons">
                        <button 
                          className="btn-approve"
                          onClick={() => handleApprove(m.approval_id)}
                        >
                          ✓ Approve
                        </button>
                        <button 
                          className="btn-reject"
                          onClick={() => handleReject(m.approval_id)}
                        >
                          ✗ Reject
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {/* 🔥 LIVE ACTION FEED */}
          {steps.map((s, i) => (
            <div key={i} className="step">
              → {s}
            </div>
          ))}

          {loading && steps.length === 0 && <div className="step">→ Thinking...</div>}
        </div>

        <div className="input-box">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask your AI employee..."
            disabled={loading}
          />
          <button onClick={sendMessage} disabled={loading || !input.trim()}>
            {loading ? "..." : "Send"}
          </button>
        </div>
      </div>
    </div>
  );
}
