import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { FaJira, FaSlack, FaSalesforce, FaHubspot } from 'react-icons/fa';
import { SiNotion } from 'react-icons/si';
import { BsDatabase, BsGear, BsCheckCircle, BsXCircle } from 'react-icons/bs';
import '../styles/tool-config.css';

const ToolConfigurationPage = () => {
  const navigate = useNavigate();
  const [connectors, setConnectors] = useState([]);
  const [configurations, setConfigurations] = useState({});
  const [fetchingConfig, setFetchingConfig] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const toolIcons = {
    jira: FaJira,
    slack: FaSlack,
    salesforce: FaSalesforce,
    hubspot: FaHubspot,
    notion: SiNotion,
  };

  useEffect(() => {
    fetchConnections();
  }, []);

  const fetchConnections = async () => {
    try {
      const response = await fetch('http://localhost:8000/tools/connections', {
        headers: {
          'X-Workspace-ID': sessionStorage.getItem('workspaceId'),
          'Authorization': `Bearer ${sessionStorage.getItem('token')}`
        }
      });

      if (!response.ok) {
        throw new Error('Failed to fetch connections');
      }

      const data = await response.json();
      setConnectors(data);
      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  const fetchToolConfiguration = async (connectorId, connectorType) => {
    setFetchingConfig(prev => ({ ...prev, [connectorId]: true }));
    setError(null);

    try {
      const response = await fetch(`http://localhost:8000/tool-config/fetch/${connectorId}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Workspace-ID': sessionStorage.getItem('workspaceId'),
          'Authorization': `Bearer ${sessionStorage.getItem('token')}`
        }
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to fetch configuration');
      }

      const data = await response.json();
      setConfigurations(prev => ({ ...prev, [connectorId]: data.configuration }));
    } catch (err) {
      setError(`Error fetching ${connectorType}: ${err.message}`);
    } finally {
      setFetchingConfig(prev => ({ ...prev, [connectorId]: false }));
    }
  };

  const getConfigSummary = (config) => {
    if (!config) return null;

    const summary = [];
    Object.keys(config).forEach(key => {
      const value = config[key];
      if (Array.isArray(value)) {
        summary.push(`${value.length} ${key}`);
      }
    });
    return summary.join(', ');
  };

  const renderConfigDetails = (connectorType, config) => {
    if (!config) return null;

    switch (connectorType) {
      case 'jira':
        return (
          <div className="config-details">
            {config.projects && (
              <div className="config-section">
                <h4><BsDatabase /> Projects ({config.projects.length})</h4>
                <ul>
                  {config.projects.map(project => (
                    <li key={project.key}>
                      <strong>{project.key}</strong>: {project.name}
                      {project.issue_types && (
                        <span className="badge">{project.issue_types.length} issue types</span>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {config.fields && (
              <div className="config-section">
                <h4>Custom Fields ({config.fields.length})</h4>
                <div className="field-grid">
                  {config.fields.slice(0, 10).map(field => (
                    <div key={field.id} className="field-badge">
                      {field.name}
                    </div>
                  ))}
                  {config.fields.length > 10 && (
                    <div className="field-badge">+{config.fields.length - 10} more</div>
                  )}
                </div>
              </div>
            )}
            {config.users && (
              <div className="config-section">
                <h4>Users ({config.users.length})</h4>
              </div>
            )}
          </div>
        );

      case 'slack':
        return (
          <div className="config-details">
            {config.channels && (
              <div className="config-section">
                <h4><BsDatabase /> Channels ({config.channels.length})</h4>
                <ul>
                  {config.channels.slice(0, 10).map(channel => (
                    <li key={channel.id}>
                      <strong>#{channel.name}</strong>
                      {channel.is_private && <span className="badge private">Private</span>}
                      <span className="badge">{channel.member_count} members</span>
                    </li>
                  ))}
                  {config.channels.length > 10 && (
                    <li className="more-items">+{config.channels.length - 10} more channels</li>
                  )}
                </ul>
              </div>
            )}
            {config.users && (
              <div className="config-section">
                <h4>Users ({config.users.length})</h4>
              </div>
            )}
          </div>
        );

      case 'notion':
        return (
          <div className="config-details">
            {config.databases && (
              <div className="config-section">
                <h4><BsDatabase /> Databases ({config.databases.length})</h4>
                <ul>
                  {config.databases.map(db => (
                    <li key={db.id}>
                      <strong>{db.title}</strong>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        );

      case 'hubspot':
        return (
          <div className="config-details">
            {config.pipelines && (
              <div className="config-section">
                <h4><BsDatabase /> Pipelines ({config.pipelines.length})</h4>
                <ul>
                  {config.pipelines.map(pipeline => (
                    <li key={pipeline.id}>
                      <strong>{pipeline.label}</strong>
                      {pipeline.stages && (
                        <span className="badge">{pipeline.stages.length} stages</span>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        );

      case 'salesforce':
        return (
          <div className="config-details">
            {config.objects && (
              <div className="config-section">
                <h4><BsDatabase /> Objects ({config.objects.length})</h4>
                <div className="field-grid">
                  {config.objects.slice(0, 10).map(obj => (
                    <div key={obj.name} className="field-badge">
                      {obj.label}
                    </div>
                  ))}
                  {config.objects.length > 10 && (
                    <div className="field-badge">+{config.objects.length - 10} more</div>
                  )}
                </div>
              </div>
            )}
          </div>
        );

      default:
        return <pre>{JSON.stringify(config, null, 2)}</pre>;
    }
  };

  if (loading) {
    return <div className="loading">Loading connections...</div>;
  }

  return (
    <div className="tool-config-page">
      <div className="page-header">
        <h1>Tool Configuration</h1>
        <p>Fetch metadata from your connected tools and configure smart defaults</p>
      </div>

      {error && (
        <div className="error-banner">
          <BsXCircle /> {error}
        </div>
      )}

      <div className="connectors-grid">
        {connectors.length === 0 ? (
          <div className="empty-state">
            <p>No tools connected yet. Connect tools to configure them.</p>
            <button onClick={() => navigate('/integrations')} className="btn-primary">
              Connect Tools
            </button>
          </div>
        ) : (
          connectors.map(connector => {
            const Icon = toolIcons[connector.connector_type] || BsGear;
            const config = configurations[connector.id];
            const isFetching = fetchingConfig[connector.id];

            return (
              <div key={connector.id} className="connector-card">
                <div className="connector-header">
                  <div className="connector-icon">
                    <Icon size={32} />
                  </div>
                  <div className="connector-info">
                    <h3>{connector.connector_name}</h3>
                    <p className="connector-type">{connector.connector_type}</p>
                    {connector.is_active ? (
                      <span className="status active">
                        <BsCheckCircle /> Active
                      </span>
                    ) : (
                      <span className="status inactive">
                        <BsXCircle /> Inactive
                      </span>
                    )}
                  </div>
                </div>

                <div className="connector-actions">
                  <button
                    className="btn-secondary"
                    onClick={() => fetchToolConfiguration(connector.id, connector.connector_type)}
                    disabled={isFetching || !connector.is_active}
                  >
                    {isFetching ? 'Fetching...' : 'Fetch Configuration'}
                  </button>
                  <button
                    className="btn-primary"
                    onClick={() => navigate(`/tools/${connector.id}/defaults`)}
                    disabled={!config}
                  >
                    <BsGear /> Configure Defaults
                  </button>
                </div>

                {config && (
                  <div className="config-summary">
                    <div className="summary-header">
                      <BsCheckCircle className="success-icon" />
                      <span>Configuration Fetched: {getConfigSummary(config)}</span>
                    </div>
                    {renderConfigDetails(connector.connector_type, config)}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};

export default ToolConfigurationPage;
