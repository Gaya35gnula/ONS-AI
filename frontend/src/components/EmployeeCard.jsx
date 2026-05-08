import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import '../styles/employee-card.css';

export default function EmployeeCard({ employee, onUpdate, onDelete }) {
  const navigate = useNavigate();
  const [isActive, setIsActive] = useState(employee.is_active !== false);
  const [isUpdating, setIsUpdating] = useState(false);

  const handleToggleActive = async () => {
    setIsUpdating(true);
    const newStatus = !isActive;
    
    try {
      const token = sessionStorage.getItem('token');
      const workspaceId = sessionStorage.getItem('workspaceId');
      
      const response = await fetch(`http://localhost:8000/employees/${employee.id}/status`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
          'X-Workspace-ID': workspaceId
        },
        body: JSON.stringify({ is_active: newStatus })
      });
      
      if (response.ok) {
        setIsActive(newStatus);
        if (onUpdate) onUpdate(employee.id, { is_active: newStatus });
      }
    } catch (err) {
      console.error('Failed to toggle employee status:', err);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleOpen = () => {
    navigate(`/employee-workspace?employee=${employee.id}`);
  };

  const handleEdit = () => {
    navigate(`/employees/${employee.id}`);
  };

  const handleDelete = async () => {
    if (!confirm(`Are you sure you want to delete ${employee.name}?`)) {
      return;
    }
    
    try {
      const token = sessionStorage.getItem('token');
      const workspaceId = sessionStorage.getItem('workspaceId');
      
      const response = await fetch(`http://localhost:8000/employees/${employee.id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
          'X-Workspace-ID': workspaceId
        }
      });
      
      if (response.ok) {
        if (onDelete) onDelete(employee.id);
      }
    } catch (err) {
      console.error('Failed to delete employee:', err);
      alert('Failed to delete employee');
    }
  };

  const getConfidenceColor = (confidence) => {
    if (confidence >= 80) return '#4ade80';
    if (confidence >= 60) return '#fbbf24';
    return '#ff2e2e';
  };

  const getStatusBadge = () => {
    if (isActive) {
      return <span className="status-badge active">● Active</span>;
    }
    return <span className="status-badge paused">○ Paused</span>;
  };

  return (
    <div className={`employee-card ${isActive ? 'active' : 'paused'}`}>
      <div className="employee-card-header">
        <div className="employee-avatar">
          {employee.name?.charAt(0).toUpperCase()}
        </div>
        <div className="employee-info">
          <h3 className="employee-name">{employee.name}</h3>
          <p className="employee-role">{employee.role || 'Employee'}</p>
          {getStatusBadge()}
        </div>
        
        <div className="status-toggle">
          <label className="switch" title={isActive ? 'Pause Employee' : 'Activate Employee'}>
            <input 
              type="checkbox" 
              checked={isActive}
              onChange={handleToggleActive}
              disabled={isUpdating}
            />
            <span className="slider"></span>
          </label>
        </div>
      </div>

      {employee.confidence_level && (
        <div className="employee-confidence">
          <div className="confidence-label">Confidence</div>
          <div className="confidence-bar">
            <div 
              className="confidence-fill"
              style={{ 
                width: `${employee.confidence_level}%`,
                background: getConfidenceColor(employee.confidence_level)
              }}
            ></div>
          </div>
          <div className="confidence-value">
            {employee.confidence_level}%
          </div>
        </div>
      )}

      {employee.knowledge_base_count > 0 && (
        <div className="employee-meta">
          <span className="meta-item">
            📚 {employee.knowledge_base_count} knowledge bases
          </span>
        </div>
      )}

      {employee.last_task && (
        <div className="employee-meta">
          <span className="meta-item">
            📋 Last: {employee.last_task}
          </span>
        </div>
      )}

      <div className="employee-actions">
        <button 
          className="btn primary" 
          onClick={handleOpen}
          disabled={!isActive}
        >
          Open
        </button>
        <button 
          className="btn secondary" 
          onClick={handleEdit}
        >
          Edit
        </button>
        <button 
          className="btn danger" 
          onClick={handleDelete}
        >
          Delete
        </button>
      </div>
    </div>
  );
}
