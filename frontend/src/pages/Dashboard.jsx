import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FiSearch, FiPlus } from "react-icons/fi";

import Sidebar from "../components/Sidebar";
import Topbar from "../components/Topbar";
import EmployeeList from "../components/EmployeeList";
import LiveMetrics from "../components/LiveMetrics";
import LiveExecutionGraph from "../components/LiveExecutionGraph";
import LiveActivityStream from "../components/LiveActivityStream";
import { wsService } from "../services/websocket";
import "../styles/dashboard.css";
import { getSessionToken } from "../services/session";
import { fetchEmployees } from "../services/api";

export default function Dashboard() {
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [wsConnected, setWsConnected] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    const token = getSessionToken();
    const workspaceId = sessionStorage.getItem('workspaceId');
    
    console.log("🔐 Dashboard: Checking authentication...");
    
    if (!token) {
      console.log("❌ No token found, redirecting to login...");
      navigate("/login");
      setLoading(false);
      return;
    }
    
    console.log("✅ Token verified, loading workspace data...");

    // Initialize WebSocket connection
    if (workspaceId && !wsService.isConnected()) {
      console.log("📡 Connecting WebSocket...");
      wsService.connect(workspaceId, token);
      
      wsService.on('connected', () => {
        console.log("✅ WebSocket connected");
        setWsConnected(true);
      });
      
      wsService.on('disconnected', () => {
        console.log("❌ WebSocket disconnected");
        setWsConnected(false);
      });
    }

    loadEmployees();

    // Cleanup on unmount
    return () => {
      // Don't disconnect WebSocket on unmount - keep it alive for other pages
    };
  }, [navigate]);

  const loadEmployees = async () => {
    try {
      const data = await fetchEmployees();
      setEmployees(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error("❌ Failed to load employees:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleEmployeeUpdate = (employeeId, updates) => {
    setEmployees(prev => prev.map(emp => 
      emp.id === employeeId ? { ...emp, ...updates } : emp
    ));
  };

  const handleEmployeeDelete = (employeeId) => {
    setEmployees(prev => prev.filter(emp => emp.id !== employeeId));
  };

  const handleRefresh = () => {
    loadEmployees();
  };

  // Filter employees based on search query
  const filteredEmployees = employees.filter(emp =>
    (emp.name && emp.name.toLowerCase().includes(searchQuery.toLowerCase())) ||
    (emp.role && emp.role.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  return (
    <div className="dashboard">
      <Sidebar />

      <div className="dashboard-main">
        <Topbar />

        <div className="dashboard-content">
          {/* Clean Premium Header */}
          <div className="cc-header">
            <div>
              <h1>Control Center</h1>
              <p className="cc-subtitle">
                Monitor and control your AI workforce in real-time
              </p>
            </div>
            <div className="cc-header-right">
              <div className="cc-search-wrapper">
                <FiSearch className="search-icon" />
                <input
                  className="cc-search"
                  placeholder="Search employees, tasks..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>
              {wsConnected && (
                <span className="ws-status connected">
                  <span className="status-dot"></span> Live
                </span>
              )}
              {!wsConnected && (
                <span className="ws-status disconnected">
                  <span className="status-dot"></span> Connecting...
                </span>
              )}
            </div>
          </div>

          {loading && (
            <div className="loading-state">
              <div className="spinner"></div>
              <p>Loading control center...</p>
            </div>
          )}

          {!loading && employees.length === 0 && (
            <div className="empty-dashboard">
              <h2>Welcome to ONS AI</h2>
              <p>Create your first AI employee to start building your autonomous workforce.</p>
              <button
                className="create-btn"
                onClick={() => navigate("/employees/create")}
              >
                <FiPlus size={16} /> Create First Employee
              </button>
              <div className="onboarding-steps">
                <div className="step">
                  <div className="step-number">1</div>
                  <div className="step-text">Create AI Employee</div>
                </div>
                <div className="step">
                  <div className="step-number">2</div>
                  <div className="step-text">Connect Tools</div>
                </div>
                <div className="step">
                  <div className="step-number">3</div>
                  <div className="step-text">Execute Tasks</div>
                </div>
              </div>
            </div>
          )}

          {!loading && employees.length > 0 && (
            <>
              {/* Live Metrics */}
              <LiveMetrics />

              {/* Employees Section */}
              <div className="dashboard-section">
                <div className="section-header">
                  <h2>AI Employees</h2>
                  <button
                    className="create-btn"
                    onClick={() => navigate("/employees/create")}
                  >
                    <FiPlus size={14} /> New Employee
                  </button>
                </div>
                
                <EmployeeList 
                  employees={filteredEmployees} 
                  onRefresh={handleRefresh}
                />
                
                {filteredEmployees.length === 0 && searchQuery && (
                  <div className="no-results">
                    <p>No employees found matching "{searchQuery}"</p>
                  </div>
                )}
              </div>

              {/* Live Execution Graph */}
              <div className="dashboard-section">
                <div className="section-header">
                  <h2>Live Execution Flow</h2>
                  <span className="section-badge">Real-time</span>
                </div>
                <LiveExecutionGraph />
              </div>

              {/* Activity Timeline */}
              <div className="dashboard-section">
                <div className="section-header">
                  <h2>Activity Timeline</h2>
                  <span className="section-badge">Live Stream</span>
                </div>
                <LiveActivityStream limit={100} />
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
