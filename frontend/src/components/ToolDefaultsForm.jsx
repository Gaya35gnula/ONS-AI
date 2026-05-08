import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { BsArrowLeft, BsCheckCircle, BsXCircle } from 'react-icons/bs';
import '../styles/tool-config.css';

const ToolDefaultsForm = () => {
  const { connectorId } = useParams();
  const navigate = useNavigate();
  
  const [connector, setConnector] = useState(null);
  const [configuration, setConfiguration] = useState(null);
  const [defaults, setDefaults] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);

  useEffect(() => {
    fetchConnectorAndConfig();
  }, [connectorId]);

  const fetchConnectorAndConfig = async () => {
    try {
      // Fetch connector details
      const connResponse = await fetch('http://localhost:8000/tools/connections', {
        headers: {
          'X-Workspace-ID': sessionStorage.getItem('workspaceId'),
          'Authorization': `Bearer ${sessionStorage.getItem('token')}`
        }
      });

      if (!connResponse.ok) {
        throw new Error('Failed to fetch connector');
      }

      const connectors = await connResponse.json();
      const currentConnector = connectors.find(c => c.id === parseInt(connectorId));
      setConnector(currentConnector);

      // Fetch configuration
      const configResponse = await fetch(`http://localhost:8000/tool-config/configurations/${connectorId}`, {
        headers: {
          'X-Workspace-ID': sessionStorage.getItem('workspaceId'),
          'Authorization': `Bearer ${sessionStorage.getItem('token')}`
        }
      });

      if (configResponse.ok) {
        const configData = await configResponse.json();
        setConfiguration(configData);
      }

      // Fetch existing defaults
      const defaultsResponse = await fetch(`http://localhost:8000/tool-config/defaults/${connectorId}`, {
        headers: {
          'X-Workspace-ID': sessionStorage.getItem('workspaceId'),
          'Authorization': `Bearer ${sessionStorage.getItem('token')}`
        }
      });

      if (defaultsResponse.ok) {
        const defaultsData = await defaultsResponse.json();
        setDefaults(defaultsData.defaults || {});
      }

      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const response = await fetch('http://localhost:8000/tool-config/defaults', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Workspace-ID': sessionStorage.getItem('workspaceId'),
          'Authorization': `Bearer ${sessionStorage.getItem('token')}`
        },
        body: JSON.stringify({
          connector_id: parseInt(connectorId),
          connector_type: connector.connector_type,
          defaults: defaults
        })
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to save defaults');
      }

      setSuccessMessage('Defaults saved successfully! Your employees will now use these settings.');
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const updateDefault = (key, value) => {
    setDefaults(prev => ({ ...prev, [key]: value }));
  };

  const renderJiraDefaults = () => {
    const projects = configuration?.find(c => c.config_type === 'projects')?.config_data || [];
    const selectedProject = projects.find(p => p.key === defaults.default_project);

    return (
      <div className="defaults-form">
        <div className="form-section">
          <h3>Default Project</h3>
          <p className="form-description">Select the project to use by default when creating issues</p>
          <select
            value={defaults.default_project || ''}
            onChange={(e) => updateDefault('default_project', e.target.value)}
            className="form-select"
          >
            <option value="">-- Select Project --</option>
            {projects.map(project => (
              <option key={project.key} value={project.key}>
                {project.key} - {project.name}
              </option>
            ))}
          </select>
        </div>

        {selectedProject && (
          <>
            <div className="form-section">
              <h3>Default Issue Type</h3>
              <p className="form-description">Select the default issue type for new tickets</p>
              <select
                value={defaults.default_issue_type || ''}
                onChange={(e) => updateDefault('default_issue_type', e.target.value)}
                className="form-select"
              >
                <option value="">-- Select Issue Type --</option>
                {selectedProject.issue_types?.map(type => (
                  <option key={type.id} value={type.name}>
                    {type.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-section">
              <h3>Default Priority</h3>
              <p className="form-description">Select the default priority for new tickets</p>
              <select
                value={defaults.default_priority || ''}
                onChange={(e) => updateDefault('default_priority', e.target.value)}
                className="form-select"
              >
                <option value="">-- Select Priority --</option>
                {selectedProject.priorities?.map(priority => (
                  <option key={priority.id} value={priority.name}>
                    {priority.name}
                  </option>
                ))}
              </select>
            </div>
          </>
        )}
      </div>
    );
  };

  const renderSlackDefaults = () => {
    const channels = configuration?.find(c => c.config_type === 'channels')?.config_data || [];

    return (
      <div className="defaults-form">
        <div className="form-section">
          <h3>Default Channel</h3>
          <p className="form-description">Select the channel to use by default for notifications</p>
          <select
            value={defaults.default_channel || ''}
            onChange={(e) => updateDefault('default_channel', e.target.value)}
            className="form-select"
          >
            <option value="">-- Select Channel --</option>
            {channels.map(channel => (
              <option key={channel.id} value={channel.id}>
                #{channel.name} {channel.is_private ? '(Private)' : ''}
              </option>
            ))}
          </select>
        </div>

        <div className="form-section">
          <h3>Notification Preferences</h3>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={defaults.include_mentions || false}
              onChange={(e) => updateDefault('include_mentions', e.target.checked)}
            />
            Include @mentions for urgent messages
          </label>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={defaults.thread_replies || false}
              onChange={(e) => updateDefault('thread_replies', e.target.checked)}
            />
            Always reply in threads
          </label>
        </div>
      </div>
    );
  };

  const renderNotionDefaults = () => {
    const databases = configuration?.find(c => c.config_type === 'databases')?.config_data || [];

    return (
      <div className="defaults-form">
        <div className="form-section">
          <h3>Default Database</h3>
          <p className="form-description">Select the database to use for creating pages</p>
          <select
            value={defaults.default_database || ''}
            onChange={(e) => updateDefault('default_database', e.target.value)}
            className="form-select"
          >
            <option value="">-- Select Database --</option>
            {databases.map(db => (
              <option key={db.id} value={db.id}>
                {db.title}
              </option>
            ))}
          </select>
        </div>
      </div>
    );
  };

  const renderHubSpotDefaults = () => {
    const pipelines = configuration?.find(c => c.config_type === 'pipelines')?.config_data || [];

    return (
      <div className="defaults-form">
        <div className="form-section">
          <h3>Default Pipeline</h3>
          <p className="form-description">Select the pipeline to use for new deals</p>
          <select
            value={defaults.default_pipeline || ''}
            onChange={(e) => updateDefault('default_pipeline', e.target.value)}
            className="form-select"
          >
            <option value="">-- Select Pipeline --</option>
            {pipelines.map(pipeline => (
              <option key={pipeline.id} value={pipeline.id}>
                {pipeline.label}
              </option>
            ))}
          </select>
        </div>
      </div>
    );
  };

  const renderSalesforceDefaults = () => {
    return (
      <div className="defaults-form">
        <div className="form-section">
          <h3>Default Object</h3>
          <p className="form-description">Salesforce defaults configuration</p>
          <p className="info-message">Salesforce defaults coming soon...</p>
        </div>
      </div>
    );
  };

  const renderDefaultsForm = () => {
    if (!connector || !configuration) {
      return <p className="info-message">Configuration not found. Please fetch configuration first.</p>;
    }

    switch (connector.connector_type) {
      case 'jira':
        return renderJiraDefaults();
      case 'slack':
        return renderSlackDefaults();
      case 'notion':
        return renderNotionDefaults();
      case 'hubspot':
        return renderHubSpotDefaults();
      case 'salesforce':
        return renderSalesforceDefaults();
      default:
        return <p className="info-message">Defaults form not available for this tool type.</p>;
    }
  };

  if (loading) {
    return <div className="loading">Loading...</div>;
  }

  return (
    <div className="tool-defaults-page">
      <div className="page-header">
        <button onClick={() => navigate('/tools/configure')} className="back-button">
          <BsArrowLeft /> Back to Configuration
        </button>
        <h1>Configure Defaults: {connector?.connector_name}</h1>
        <p>Set default values to make your employees smarter and faster</p>
      </div>

      {error && (
        <div className="error-banner">
          <BsXCircle /> {error}
        </div>
      )}

      {successMessage && (
        <div className="success-banner">
          <BsCheckCircle /> {successMessage}
        </div>
      )}

      {renderDefaultsForm()}

      <div className="form-actions">
        <button onClick={handleSave} disabled={saving} className="btn-primary">
          {saving ? 'Saving...' : 'Save Defaults'}
        </button>
        <button onClick={() => navigate('/tools/configure')} className="btn-secondary">
          Cancel
        </button>
      </div>

      <div className="info-box">
        <h4>ℹ️ How Smart Defaults Work</h4>
        <ul>
          <li>Your employees will automatically use these defaults when executing actions</li>
          <li>They'll only ask for information that isn't set here</li>
          <li>The system learns from your usage patterns to improve over time</li>
          <li>You can override defaults on a per-request basis if needed</li>
        </ul>
      </div>
    </div>
  );
};

export default ToolDefaultsForm;
