import React, { useState } from 'react';
import { FiMoreVertical, FiEdit2, FiTrash2 } from 'react-icons/fi';
import { useNavigate } from 'react-router-dom';
import '../styles/employee-list.css';

export default function EmployeeList({ employees, onRefresh }) {
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(null);

  const handleDelete = async (emp) => {
    if (!confirm(`Are you sure you want to delete ${emp.name || 'this employee'}?`)) {
      return;
    }

    try {
      const token = sessionStorage.getItem('token');
      const workspaceId = sessionStorage.getItem('workspaceId');

      const response = await fetch(`http://localhost:8000/employees/${emp.id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
          'X-Workspace-ID': workspaceId
        }
      });

      if (response.ok) {
        if (onRefresh) onRefresh();
      } else {
        alert('Failed to delete employee');
      }
    } catch (err) {
      console.error('Failed to delete employee:', err);
      alert('Failed to delete employee');
    }
  };

  const handleOpen = (emp) => {
    navigate(`/employees/${emp.id}`);
  };

  const handleEdit = (emp) => {
    // For now, edit also opens the workspace (can be changed to a separate edit page later)
    navigate(`/employees/${emp.id}`);
  };

  const getStatusClass = (emp) => {
    if (emp.status === 'active' || emp.runtime_state !== 'idle') {
      return 'status-active';
    }
    return 'status-paused';
  };

  const getStatusText = (emp) => {
    if (emp.status === 'active' || emp.runtime_state !== 'idle') {
      return 'ACTIVE';
    }
    return 'PAUSED';
  };

  const getInitial = (name) => {
    if (!name) return '?';
    return name.charAt(0).toUpperCase();
  };

  return (
    <div className="employee-list">
      {employees.map((emp) => (
        <div key={emp.id} className="employee-row">
          
          {/* LEFT - Employee Info */}
          <div className="employee-info">
            <div className="avatar">{getInitial(emp.name)}</div>
            <div className="employee-details">
              <h4>{emp.name || 'Unnamed Employee'}</h4>
              <p>{emp.role || 'Employee'}</p>
            </div>
          </div>

          {/* CENTER - Status */}
          <div className={`employee-status ${getStatusClass(emp)}`}>
            {getStatusText(emp)}
          </div>

          {/* RIGHT - Actions */}
          <div className="employee-actions">
            <button
              className="open-btn"
              onClick={() => handleOpen(emp)}
            >
              Open
            </button>

            <div 
              className="menu-wrapper"
              onMouseEnter={() => setMenuOpen(emp.id)}
              onMouseLeave={() => setMenuOpen(null)}
            >
              <button className="menu-btn">
                <FiMoreVertical size={18} />
              </button>

              {menuOpen === emp.id && (
                <div className="dropdown-menu">
                  <button onClick={() => handleEdit(emp)}>
                    <FiEdit2 size={14} /> Edit
                  </button>
                  <button onClick={() => handleDelete(emp)} className="delete-option">
                    <FiTrash2 size={14} /> Delete
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
