import { useState, useEffect } from "react";
import { createNangoSessionToken } from "../services/api";
import { openNangoConnect } from "../services/nango";

const TOOLS_CATALOG = [
  { key: "jira", name: "Jira", types: ["Issues", "Projects", "Users", "Sprints"] },
  { key: "slack", name: "Slack", types: ["Messages", "Channels", "Users", "Reactions"] },
  { key: "notion", name: "Notion", types: ["Pages", "Databases", "Comments", "Blocks"] },
  { key: "google-drive", name: "Google Drive", types: ["Files", "Folders", "Permissions", "Sharing"] },
  { key: "gmail", name: "Gmail", types: ["Send Email", "Read Emails", "Labels", "Attachments"] },
  { key: "salesforce", name: "Salesforce", types: ["Leads", "Contacts", "Deals", "Reports"] },
  { key: "hubspot", name: "HubSpot", types: ["Contacts", "Deals", "Emails", "Tasks"] },
  { key: "stripe", name: "Stripe", types: ["Payments", "Customers", "Invoices", "Subscriptions"] },
  { key: "shopify", name: "Shopify", types: ["Orders", "Products", "Customers", "Inventory"] },
  { key: "zendesk", name: "Zendesk", types: ["Tickets", "Users", "Comments", "Tags"] },
  { key: "asana", name: "Asana", types: ["Tasks", "Projects", "Teams", "Comments"] },
  { key: "trello", name: "Trello", types: ["Boards", "Cards", "Lists", "Members"] },
  { key: "clickup", name: "ClickUp", types: ["Tasks", "Docs", "Goals", "Time Tracking"] },
  { key: "linear", name: "Linear", types: ["Issues", "Projects", "Teams", "Cycles"] },
  { key: "discord", name: "Discord", types: ["Messages", "Channels", "Roles", "Webhooks"] },
  { key: "microsoft-teams", name: "Microsoft Teams", types: ["Chats", "Meetings", "Channels", "Files"] },
  { key: "outlook", name: "Outlook", types: ["Emails", "Calendar", "Contacts", "Tasks"] },
  { key: "dropbox", name: "Dropbox", types: ["Files", "Sharing", "Folders", "Paper"] },
  { key: "airtable", name: "Airtable", types: ["Records", "Bases", "Tables", "Views"] },
  { key: "calendly", name: "Calendly", types: ["Events", "Bookings", "Availability"] },
  { key: "zoom", name: "Zoom", types: ["Meetings", "Recordings", "Webinars"] },
  { key: "github", name: "GitHub", types: ["Repos", "Issues", "PRs", "Actions"] },
  { key: "gitlab", name: "GitLab", types: ["Repos", "Pipelines", "Issues", "MRs"] },
  { key: "bitbucket", name: "Bitbucket", types: ["Repos", "Commits", "Pipelines"] },
  { key: "twilio", name: "Twilio", types: ["SMS", "Calls", "WhatsApp"] },
  { key: "sendgrid", name: "SendGrid", types: ["Emails", "Templates", "Lists"] },
  { key: "mailchimp", name: "Mailchimp", types: ["Campaigns", "Audiences", "Reports"] },
  { key: "intercom", name: "Intercom", types: ["Messages", "Users", "Conversations"] },
  { key: "freshdesk", name: "Freshdesk", types: ["Tickets", "Contacts", "Groups"] },
  { key: "zoho-crm", name: "Zoho CRM", types: ["Leads", "Deals", "Contacts"] },
  { key: "quickbooks", name: "QuickBooks", types: ["Invoices", "Expenses", "Customers"] },
  { key: "xero", name: "Xero", types: ["Invoices", "Accounts", "Contacts"] },
  { key: "paypal", name: "PayPal", types: ["Payments", "Transactions", "Invoices"] },
  { key: "wise", name: "Wise", types: ["Transfers", "Balances", "Recipients"] },
  { key: "snowflake", name: "Snowflake", types: ["Queries", "Tables", "Warehouses"] },
  { key: "postgresql", name: "PostgreSQL", types: ["Tables", "Queries", "Indexes"] },
  { key: "mongodb", name: "MongoDB", types: ["Collections", "Documents", "Aggregations"] },
  { key: "firebase", name: "Firebase", types: ["Auth", "Database", "Storage"] },
  { key: "supabase", name: "Supabase", types: ["Tables", "Auth", "Storage"] },
  { key: "aws-s3", name: "AWS S3", types: ["Buckets", "Files", "ACLs"] },
  { key: "google-sheets", name: "Google Sheets", types: ["Rows", "Sheets", "Charts"] },
  { key: "excel", name: "Excel", types: ["Sheets", "Cells", "Formulas"] },
  { key: "power-bi", name: "Power BI", types: ["Reports", "Dashboards", "Datasets"] },
  { key: "tableau", name: "Tableau", types: ["Dashboards", "Data Sources", "Workbooks"] },
  { key: "segment", name: "Segment", types: ["Events", "Users", "Sources"] },
  { key: "mixpanel", name: "Mixpanel", types: ["Events", "Analytics", "Cohorts"] },
  { key: "amplitude", name: "Amplitude", types: ["Events", "Users", "Funnels"] },
  { key: "hotjar", name: "Hotjar", types: ["Sessions", "Heatmaps", "Surveys"] },
  { key: "webhooks", name: "Webhooks", types: ["Triggers", "Events", "Payloads"] }
];

export default function StepTools({ data, setData, next, back }) {
  const [mode, setMode] = useState("existing");
  const [selectedTool, setSelectedTool] = useState(null);
  const [selectedTypes, setSelectedTypes] = useState({});
  const [connectedTools, setConnectedTools] = useState({});
  const [assignedTools, setAssignedTools] = useState(data.assignedTools || {});
  const [connecting, setConnecting] = useState(null);
  const [error, setError] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  
  const [customTool, setCustomTool] = useState({
    name: data.customTool?.name || "",
    apiEndpoint: data.customTool?.apiEndpoint || "",
    authType: data.customTool?.authType || "api-key",
    authConfig: data.customTool?.authConfig || {},
    instructions: data.customTool?.instructions || "",
    documents: data.customTool?.documents || []
  });
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [uploading, setUploading] = useState(false);

  // Fetch existing connections on mount
  useEffect(() => {
    fetchConnections();
  }, []);

  const fetchConnections = async () => {
    try {
      const response = await fetch('/api/nango/connections', {
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('token')}`
        }
      });
      
      if (response.ok) {
        const result = await response.json();
        setConnectedTools(result.connections || {});
      }
    } catch (err) {
      console.error("Failed to fetch connections:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const updatedData = { 
      ...data, 
      tools: Object.keys(assignedTools),
      assignedTools,
      connectedTools,
      toolTypes: selectedTypes 
    };
    
    if (mode === "custom" && customTool.name) {
      updatedData.customTool = customTool;
    }
    
    setData(updatedData);
  }, [assignedTools, connectedTools, selectedTypes, customTool]);

  const handleFileUpload = async (e) => {
    const files = Array.from(e.target.files);
    if (files.length === 0) return;

    setUploading(true);
    setError("");

    try {
      const formData = new FormData();
      files.forEach(file => {
        formData.append('files', file);
      });

      const response = await fetch('/api/upload/knowledge', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('token')}`
        },
        body: formData
      });

      if (!response.ok) {
        throw new Error('Failed to upload files');
      }

      const result = await response.json();
      
      setUploadedFiles([...uploadedFiles, ...result.files]);
      setCustomTool({
        ...customTool,
        documents: [...customTool.documents, ...result.files.map(f => f.path)]
      });
    } catch (err) {
      setError(err.message || "Failed to upload files");
    } finally {
      setUploading(false);
    }
  };

  const removeDocument = (index) => {
    const newDocs = customTool.documents.filter((_, i) => i !== index);
    const newFiles = uploadedFiles.filter((_, i) => i !== index);
    setCustomTool({ ...customTool, documents: newDocs });
    setUploadedFiles(newFiles);
  };

  const handleConnect = async (toolKey) => {
    setConnecting(toolKey);
    setError("");

    try {
      const session = await createNangoSessionToken({
        allowedIntegrations: [toolKey]
      });

      const sessionToken = session?.sessionToken || session?.session_token || session?.token;
      if (!sessionToken) {
        throw new Error("Failed to create connection session");
      }

      openNangoConnect({
        sessionToken,
        onEvent: async (event) => {
          console.log("Nango event:", event); // Debug log
          
          if (event.type === "connect") {
            const connectionId = event.connectionId || event.payload?.connectionId;
            const providerConfigKey = event.providerConfigKey || event.payload?.providerConfigKey || toolKey;
            
            if (connectionId) {
              try {
                // Save to backend immediately
                const response = await fetch('/api/nango/save-connection', {
                  method: 'POST',
                  headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                  },
                  body: JSON.stringify({
                    tool: toolKey,
                    connectionId: connectionId,
                    providerConfigKey: providerConfigKey
                  })
                });

                if (response.ok) {
                  const result = await response.json();
                  
                  // Update local state
                  setConnectedTools(prev => ({
                    ...prev,
                    [toolKey]: {
                      connectionId: connectionId,
                      providerConfigKey: providerConfigKey,
                      cloudId: result.cloudId,
                      status: "connected",
                      connectedAt: new Date().toISOString()
                    }
                  }));
                  
                  setError("");
                  setConnecting(null);
                } else {
                  throw new Error("Failed to save connection to backend");
                }
              } catch (saveErr) {
                console.error("Error saving connection:", saveErr);
                setError("Connection succeeded but failed to save. Please try again.");
                setConnecting(null);
              }
            }
          } else if (event.type === "close") {
            setConnecting(null);
          }
        }
      });
    } catch (err) {
      setError(err.message || "Failed to connect tool");
      setConnecting(null);
    }
  };

  const handleDisconnect = async (toolKey) => {
    try {
      // Delete from backend
      const token = localStorage.getItem("token");
      const response = await fetch("/api/nango/delete-connection", {
        method: "DELETE",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({ tool: toolKey })
      });
      
      if (!response.ok) {
        throw new Error("Failed to delete connection");
      }
      
      // Update local state
      const updated = { ...connectedTools };
      delete updated[toolKey];
      setConnectedTools(updated);
      
      // Also unassign from employee
      const updatedAssigned = { ...assignedTools };
      delete updatedAssigned[toolKey];
      setAssignedTools(updatedAssigned);
      
      const updatedTypes = { ...selectedTypes };
      delete updatedTypes[toolKey];
      setSelectedTypes(updatedTypes);
    } catch (err) {
      console.error("Error disconnecting:", err);
      setError("Failed to disconnect tool. Please try again.");
    }
  };

  const toggleType = (toolKey, type) => {
    setSelectedTypes(prev => {
      const toolTypes = prev[toolKey] || [];
      const updated = toolTypes.includes(type)
        ? toolTypes.filter(t => t !== type)
        : [...toolTypes, type];
      
      return {
        ...prev,
        [toolKey]: updated
      };
    });
  };

  const toggleAssign = (toolKey) => {
    setAssignedTools(prev => {
      const updated = { ...prev };
      if (updated[toolKey]) {
        delete updated[toolKey];
      } else {
        updated[toolKey] = true;
      }
      return updated;
    });
  };

  const filteredTools = TOOLS_CATALOG.filter(tool =>
    tool.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const isConnected = (toolKey) => {
    return !!connectedTools[toolKey] && connectedTools[toolKey].status === "connected";
  };

  const isAssigned = (toolKey) => {
    return !!assignedTools[toolKey];
  };

  return (
    <div className="card">
      <h2>Tools Configuration</h2>
      <p>Select and configure tools that this AI employee will use.</p>

      {error && <div className="error-message">{error}</div>}
      
      {loading && (
        <div style={{ textAlign: 'center', padding: '20px', color: '#666', fontSize: '14px' }}>
          🔄 Loading your connections...
        </div>
      )}

      <div className="mode-switch" style={{ marginBottom: "20px" }}>
        <button
          className={`button ${mode === "existing" ? "button-primary" : "button-secondary"}`}
          onClick={() => setMode("existing")}
          style={{ marginRight: "10px" }}
        >
          Connect Existing Tools
        </button>
        <button
          className={`button ${mode === "custom" ? "button-primary" : "button-secondary"}`}
          onClick={() => setMode("custom")}
        >
          Train Custom AI Employee
        </button>
      </div>

      {mode === "existing" && (
        <>
          <input
            className="input"
            placeholder="Search tools..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ marginBottom: "20px" }}
          />

          <div className="tools-container">
            <div className="tools-list">
              {filteredTools.map((tool) => (
                <div
                  key={tool.key}
                  className={`tool-item ${selectedTool?.key === tool.key ? "active" : ""} ${
                    isAssigned(tool.key) ? "connected" : ""
                  }`}
                  onClick={() => setSelectedTool(tool)}
                >
                  <div className="tool-item-content">
                    <span className="tool-name">{tool.name}</span>
                    {isAssigned(tool.key) ? (
                      <span className="tool-badge">Assigned</span>
                    ) : isConnected(tool.key) ? (
                      <span className="tool-badge" style={{ background: "rgba(255,255,255,0.08)", color: "#b0b5c0" }}>Available</span>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>

            <div className="tool-types">
              {selectedTool ? (
                <>
                  <div className="tool-header">
                    <h3>{selectedTool.name}</h3>
                    {!isConnected(selectedTool.key) ? (
                      <button
                        className="button button-primary"
                        onClick={() => handleConnect(selectedTool.key)}
                        disabled={connecting === selectedTool.key}
                        style={{ fontSize: "14px", padding: "8px 16px" }}
                      >
                        {connecting === selectedTool.key ? (
                          <>
                            <span className="loading-spinner"></span>
                            Connecting...
                          </>
                        ) : (
                          "Connect"
                        )}
                      </button>
                    ) : (
                      <button
                        className="button button-secondary"
                        onClick={() => handleDisconnect(selectedTool.key)}
                        style={{ fontSize: "14px", padding: "8px 16px" }}
                      >
                        Disconnect
                      </button>
                    )}
                  </div>

                  {isConnected(selectedTool.key) ? (
                    <>
                      {/* Assign toggle - employee level */}
                      <div
                        onClick={() => toggleAssign(selectedTool.key)}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          padding: "12px 16px",
                          marginBottom: "16px",
                          borderRadius: "8px",
                          background: isAssigned(selectedTool.key) ? "rgba(0, 200, 83, 0.08)" : "rgba(255,255,255,0.04)",
                          border: isAssigned(selectedTool.key) ? "1px solid rgba(0, 200, 83, 0.3)" : "1px solid rgba(255,255,255,0.08)",
                          cursor: "pointer",
                          transition: "all 0.2s ease",
                        }}
                      >
                        <div>
                          <div style={{ fontSize: "14px", fontWeight: 600, color: isAssigned(selectedTool.key) ? "#00c853" : "#b0b5c0" }}>
                            {isAssigned(selectedTool.key) ? "Assigned to this employee" : "Not assigned to this employee"}
                          </div>
                          <div style={{ fontSize: "12px", color: "#777", marginTop: "2px" }}>
                            {isAssigned(selectedTool.key)
                              ? "This employee can use this tool"
                              : "Click to assign this tool to the employee"}
                          </div>
                        </div>
                        <div style={{
                          width: "44px",
                          height: "24px",
                          borderRadius: "12px",
                          background: isAssigned(selectedTool.key) ? "#00c853" : "rgba(255,255,255,0.12)",
                          position: "relative",
                          transition: "background 0.2s ease",
                          flexShrink: 0,
                        }}>
                          <div style={{
                            width: "18px",
                            height: "18px",
                            borderRadius: "50%",
                            background: "#fff",
                            position: "absolute",
                            top: "3px",
                            left: isAssigned(selectedTool.key) ? "23px" : "3px",
                            transition: "left 0.2s ease",
                            boxShadow: "0 1px 3px rgba(0,0,0,0.3)",
                          }} />
                        </div>
                      </div>

                      {isAssigned(selectedTool.key) && (
                        <>
                          <p style={{ color: "#b0b5c0", fontSize: "14px", marginBottom: "20px" }}>
                            Select which capabilities this AI employee can use:
                          </p>
                          <div className="type-list">
                            {selectedTool.types.map((type) => (
                              <label key={type} className="type-item">
                                <input
                                  type="checkbox"
                                  checked={(selectedTypes[selectedTool.key] || []).includes(type)}
                                  onChange={() => toggleType(selectedTool.key, type)}
                                />
                                <span>{type}</span>
                              </label>
                            ))}
                          </div>
                        </>
                      )}
                    </>
                  ) : (
                    <p style={{ color: "#777", fontSize: "14px", marginTop: "20px" }}>
                      Connect this tool to configure its capabilities
                    </p>
                  )}
                </>
              ) : (
                <div style={{ color: "#777", textAlign: "center", marginTop: "60px" }}>
                  <p>Select a tool from the list to view details and connect</p>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {mode === "custom" && (
        <div style={{ marginTop: "20px" }}>
          <div className="training-header">
            <h3 style={{ fontSize: "20px", marginBottom: "10px", color: "#ffffff" }}>
              Train Your AI Employee
            </h3>
            <p style={{ color: "#b0b5c0", fontSize: "14px", marginBottom: "30px" }}>
              Like onboarding a real hire - provide tools, knowledge, and instructions
            </p>
          </div>

          {/* Tool Setup - Optional */}
          <div className="training-section">
            <h4 style={{ fontSize: "16px", marginBottom: "15px", color: "#d0d5dd" }}>
              1. Tool Setup (Optional)
            </h4>
            <div className="form-group">
              <label className="form-label">Tool Name</label>
              <input 
                className="input" 
                placeholder="e.g. Internal CRM, Custom API" 
                value={customTool.name}
                onChange={(e) => setCustomTool({ ...customTool, name: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">API Endpoint</label>
              <input 
                className="input" 
                placeholder="https://api.yourcompany.com" 
                value={customTool.apiEndpoint}
                onChange={(e) => setCustomTool({ ...customTool, apiEndpoint: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Authentication Type</label>
              <select 
                className="input"
                value={customTool.authType}
                onChange={(e) => setCustomTool({ ...customTool, authType: e.target.value })}
              >
                <option value="api-key">API Key</option>
                <option value="oauth2">OAuth 2.0</option>
                <option value="basic">Basic Auth</option>
                <option value="bearer">Bearer Token</option>
              </select>
            </div>
          </div>

          {/* Knowledge Training - Required */}
          <div className="training-section" style={{ marginTop: "30px" }}>
            <h4 style={{ fontSize: "16px", marginBottom: "15px", color: "#d0d5dd" }}>
              2. Knowledge Training (Required)
            </h4>
            <p style={{ color: "#b0b5c0", fontSize: "13px", marginBottom: "15px" }}>
              Upload company knowledge: SOPs, policies, documentation, guidelines
            </p>
            
            <div className="file-upload-area">
              <label htmlFor="file-upload" className="file-upload-label">
                <div style={{ textAlign: "center", padding: "30px" }}>
                  <div style={{ fontSize: "40px", marginBottom: "15px" }}>📚</div>
                  <div style={{ fontSize: "14px", color: "#d0d5dd", marginBottom: "8px" }}>
                    {uploading ? "Uploading..." : "Click to upload or drag and drop"}
                  </div>
                  <div style={{ fontSize: "12px", color: "#777" }}>
                    PDF, DOCX, TXT, MD (Max 10MB each)
                  </div>
                </div>
              </label>
              <input
                id="file-upload"
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.md"
                onChange={handleFileUpload}
                style={{ display: "none" }}
                disabled={uploading}
              />
            </div>

            {uploadedFiles.length > 0 && (
              <div className="uploaded-files" style={{ marginTop: "15px" }}>
                {uploadedFiles.map((file, index) => (
                  <div key={index} className="uploaded-file-item">
                    <span style={{ flex: 1, fontSize: "14px" }}>📄 {file.name}</span>
                    <span style={{ color: "#777", fontSize: "12px", marginRight: "10px" }}>
                      {(file.size / 1024).toFixed(1)} KB
                    </span>
                    <button
                      onClick={() => removeDocument(index)}
                      style={{
                        background: "transparent",
                        border: "none",
                        color: "#ff2e2e",
                        cursor: "pointer",
                        fontSize: "18px"
                      }}
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Instructions - Required */}
          <div className="training-section" style={{ marginTop: "30px" }}>
            <h4 style={{ fontSize: "16px", marginBottom: "15px", color: "#d0d5dd" }}>
              3. Behavior Instructions (Required)
            </h4>
            <p style={{ color: "#b0b5c0", fontSize: "13px", marginBottom: "15px" }}>
              Like a manager briefing - how should this AI employee behave?
            </p>
            <div className="form-group">
              <textarea
                className="textarea"
                placeholder="Example:&#10;&#10;You are a customer support assistant.&#10;- Always reply politely and professionally&#10;- Use company tone of voice&#10;- Reference uploaded SOPs when answering&#10;- Escalate urgent issues to human team&#10;- Keep responses concise and helpful"
                value={customTool.instructions}
                onChange={(e) => setCustomTool({ ...customTool, instructions: e.target.value })}
                style={{ minHeight: "150px" }}
              />
            </div>
          </div>
        </div>
      )}

      <div className="button-group">
        <button className="button button-secondary" onClick={back}>
          Back
        </button>
        <button
          className="button button-primary"
          onClick={next}
          disabled={
            mode === "existing" 
              ? Object.keys(assignedTools).length === 0 
              : !customTool.instructions || customTool.documents.length === 0
          }
        >
          Next
        </button>
      </div>
    </div>
  );
}
