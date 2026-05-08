import React, { useState, useEffect } from 'react';
import { wsService, WS_EVENTS } from '../services/websocket';
import { FiUsers, FiActivity, FiZap, FiCreditCard, FiCheckCircle, FiTool } from 'react-icons/fi';
import '../styles/metrics.css';

const LiveMetrics = () => {
  const [metrics, setMetrics] = useState({
    totalEmployees: 0,
    activeEmployees: 0,
    runningTasks: 0,
    creditsLeft: 0,
    tasksCompleted: 0,
    toolExecutions: 0
  });

  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchMetrics();

    // Listen for real-time updates
    const unsubMetrics = wsService.on(WS_EVENTS.METRICS_UPDATE, (data) => {
      setMetrics(prev => ({ ...prev, ...data.metrics }));
    });

    const unsubEmployee = wsService.on(WS_EVENTS.EMPLOYEE_STATUS_CHANGE, (data) => {
      if (data.status === 'active') {
        setMetrics(prev => ({ ...prev, activeEmployees: prev.activeEmployees + 1 }));
      } else {
        setMetrics(prev => ({ ...prev, activeEmployees: Math.max(0, prev.activeEmployees - 1) }));
      }
    });

    const unsubTask = wsService.on(WS_EVENTS.TASK_UPDATED, (data) => {
      if (data.status === 'running') {
        setMetrics(prev => ({ ...prev, runningTasks: prev.runningTasks + 1 }));
      } else if (data.status === 'completed') {
        setMetrics(prev => ({ 
          ...prev, 
          runningTasks: Math.max(0, prev.runningTasks - 1),
          tasksCompleted: prev.tasksCompleted + 1
        }));
      } else if (data.status === 'failed') {
        setMetrics(prev => ({ ...prev, runningTasks: Math.max(0, prev.runningTasks - 1) }));
      }
    });

    const unsubTool = wsService.on(WS_EVENTS.TOOL_EXECUTED, () => {
      setMetrics(prev => ({ ...prev, toolExecutions: prev.toolExecutions + 1 }));
    });

    // Refresh metrics every 30 seconds
    const interval = setInterval(fetchMetrics, 30000);

    return () => {
      unsubMetrics();
      unsubEmployee();
      unsubTask();
      unsubTool();
      clearInterval(interval);
    };
  }, []);

  const fetchMetrics = async () => {
    try {
      const token = sessionStorage.getItem('token');
      const workspaceId = sessionStorage.getItem('workspaceId');
      
      const response = await fetch('http://localhost:8000/metrics/dashboard', {
        headers: {
          'Authorization': `Bearer ${token}`,
          'X-Workspace-ID': workspaceId
        }
      });
      
      if (response.ok) {
        const data = await response.json();
        setMetrics(data);
      }
    } catch (err) {
      console.error('Failed to fetch metrics:', err);
    } finally {
      setLoading(false);
    }
  };

  const MetricCard = ({ icon: Icon, label, value, trend }) => (
    <div className="metric-card">
      <div className="metric-icon">
        <Icon size={20} />
      </div>
      <div className="metric-content">
        <div className="metric-label">{label}</div>
        <div className="metric-value">
          {loading ? '...' : value.toLocaleString()}
        </div>
        {trend && <div className="metric-trend">{trend}</div>}
      </div>
    </div>
  );

  return (
    <div className="live-metrics">
      <MetricCard 
        icon={FiUsers}
        label="Employees"
        value={metrics.totalEmployees}
      />
      <MetricCard 
        icon={FiActivity}
        label="Active"
        value={metrics.activeEmployees}
        trend={metrics.activeEmployees > 0 ? '• Online' : ''}
      />
      <MetricCard 
        icon={FiZap}
        label="Running"
        value={metrics.runningTasks}
        trend={metrics.runningTasks > 0 ? '• Live' : ''}
      />
      <MetricCard 
        icon={FiCreditCard}
        label="Credits"
        value={metrics.creditsLeft}
      />
      <MetricCard 
        icon={FiCheckCircle}
        label="Completed"
        value={metrics.tasksCompleted}
      />
      <MetricCard 
        icon={FiTool}
        label="Tools Used"
        value={metrics.toolExecutions}
      />
    </div>
  );
};

export default LiveMetrics;
