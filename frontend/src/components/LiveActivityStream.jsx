import React, { useState, useEffect, useRef } from 'react';
import { wsService, WS_EVENTS } from '../services/websocket';
import '../styles/activity-stream.css';

const LiveActivityStream = ({ limit = 50 }) => {
  const [activities, setActivities] = useState([]);
  const streamRef = useRef(null);
  const [autoScroll, setAutoScroll] = useState(true);

  useEffect(() => {
    // Fetch recent activities on mount
    fetchRecentActivities();

    // Listen for new activities via WebSocket
    const unsubActivity = wsService.on(WS_EVENTS.ACTIVITY, handleNewActivity);
    const unsubToolExec = wsService.on(WS_EVENTS.TOOL_EXECUTED, handleToolExecution);
    const unsubTaskUpdate = wsService.on(WS_EVENTS.TASK_UPDATED, handleTaskUpdate);

    return () => {
      unsubActivity();
      unsubToolExec();
      unsubTaskUpdate();
    };
  }, []);

  useEffect(() => {
    // Auto-scroll to bottom when new activity arrives
    if (autoScroll && streamRef.current) {
      streamRef.current.scrollTop = streamRef.current.scrollHeight;
    }
  }, [activities, autoScroll]);

  const fetchRecentActivities = async () => {
    try {
      const token = sessionStorage.getItem('token');
      const workspaceId = sessionStorage.getItem('workspaceId');
      
      const response = await fetch(`http://localhost:8000/activity/recent?limit=${limit}`, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'X-Workspace-ID': workspaceId
        }
      });
      
      if (response.ok) {
        const data = await response.json();
        setActivities(data.activities || []);
      }
    } catch (err) {
      console.error('Failed to fetch activities:', err);
    }
  };

  const handleNewActivity = (data) => {
    const activity = {
      id: data.id || Date.now(),
      timestamp: new Date(data.timestamp || Date.now()),
      type: data.activity_type || 'info',
      actor: data.actor,
      action: data.action,
      target: data.target,
      details: data.details,
      status: data.status || 'success'
    };
    
    setActivities(prev => [activity, ...prev].slice(0, limit));
  };

  const handleToolExecution = (data) => {
    const activity = {
      id: Date.now(),
      timestamp: new Date(),
      type: 'tool_execution',
      actor: data.employee_name || 'Employee',
      action: data.tool_action,
      target: data.tool_name,
      details: data.result?.summary || 'Executed successfully',
      status: data.success ? 'success' : 'error'
    };
    
    setActivities(prev => [activity, ...prev].slice(0, limit));
  };

  const handleTaskUpdate = (data) => {
    const activity = {
      id: Date.now(),
      timestamp: new Date(),
      type: 'task',
      actor: data.employee_name || 'System',
      action: `Task ${data.status}`,
      target: data.task_name,
      details: data.message,
      status: data.status === 'completed' ? 'success' : 'info'
    };
    
    setActivities(prev => [activity, ...prev].slice(0, limit));
  };

  const getActivityIcon = (type) => {
    const icons = {
      'tool_execution': '⚡',
      'task': '📋',
      'jira': '🎫',
      'slack': '💬',
      'employee': '🤖',
      'approval': '✋',
      'info': '📡',
      'error': '❌',
      'success': '✅'
    };
    return icons[type] || '📍';
  };

  const formatTimestamp = (timestamp) => {
    const now = new Date();
    const diff = now - timestamp;
    
    if (diff < 60000) return 'Just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    if (diff < 86400000) return timestamp.toLocaleTimeString('en-US', { 
      hour: 'numeric', 
      minute: '2-digit',
      hour12: true 
    });
    return timestamp.toLocaleDateString('en-US', { 
      month: 'short', 
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit'
    });
  };

  const handleScroll = (e) => {
    const { scrollTop, scrollHeight, clientHeight } = e.target;
    const isAtBottom = scrollHeight - scrollTop - clientHeight < 50;
    setAutoScroll(isAtBottom);
  };

  return (
    <div className="activity-stream">
      <div className="stream-header">
        <h3>📡 Live Activity Stream</h3>
        <div className="stream-controls">
          <label className="auto-scroll-toggle">
            <input 
              type="checkbox" 
              checked={autoScroll}
              onChange={(e) => setAutoScroll(e.target.checked)}
            />
            Auto-scroll
          </label>
          <span className="activity-count">{activities.length} events</span>
        </div>
      </div>

      <div 
        className="stream-content" 
        ref={streamRef}
        onScroll={handleScroll}
      >
        {activities.length === 0 ? (
          <div className="empty-stream">
            <p>No activity yet. Waiting for events...</p>
          </div>
        ) : (
          activities.map(activity => (
            <div 
              key={activity.id} 
              className={`activity-item ${activity.status}`}
            >
              <div className="activity-icon">
                {getActivityIcon(activity.type)}
              </div>
              <div className="activity-content">
                <div className="activity-header">
                  <span className="activity-actor">{activity.actor}</span>
                  <span className="activity-arrow">→</span>
                  <span className="activity-action">{activity.action}</span>
                  {activity.target && (
                    <>
                      <span className="activity-arrow">→</span>
                      <span className="activity-target">{activity.target}</span>
                    </>
                  )}
                </div>
                {activity.details && (
                  <div className="activity-details">{activity.details}</div>
                )}
              </div>
              <div className="activity-timestamp">
                {formatTimestamp(activity.timestamp)}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export default LiveActivityStream;
