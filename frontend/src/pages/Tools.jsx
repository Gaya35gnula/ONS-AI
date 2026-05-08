import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import Modal from "../components/Modal";
import { connectTool, createNangoSessionToken, fetchTools } from "../services/api";
import { openNangoConnect } from "../services/nango";

export default function Tools() {
  const navigate = useNavigate();
  const [tools, setTools] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");

  const handleOAuthConnect = async (toolKey) => {
    try {
      setError("");
      const session = await createNangoSessionToken({
        allowedIntegrations: [toolKey],
      });

      const sessionToken = session?.sessionToken || session?.session_token || session?.token;
      if (!sessionToken) {
        throw new Error("Nango session token was not returned by backend.");
      }

      openNangoConnect({
        sessionToken,
        onEvent: (event) => {
          if (event?.type === "connect") {
            void load();
          }
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start connector flow.");
    }
  };

  const load = async () => {
    try {
      setLoading(true);
      setError("");
      const data = await fetchTools();
      setTools(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load tools.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleConnect = async () => {
    try {
      await connectTool({ name });
      setOpen(false);
      setName("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to connect tool.");
    }
  };

  if (loading) return <Loader label="Loading tools..." />;
  if (error) return <EmptyState title="Failed to load tools" description={error} />;

  return (
    <section className="stackLarge">
      <div className="pageHeader">
        <h2>Connect Tools</h2>
        <div style={{ display: 'flex', gap: '1rem' }}>
          <button className="button" onClick={() => navigate('/tools/configure')}>
            Configure Tools
          </button>
          <button className="button buttonGradient" onClick={() => setOpen(true)}>
            Connect New Tool
          </button>
        </div>
      </div>

      <div className="stack">
        <button className="button" onClick={() => handleOAuthConnect("slack")}>Connect Slack</button>
        <button className="button" onClick={() => handleOAuthConnect("jira")}>Connect Jira</button>
        <button className="button" onClick={() => handleOAuthConnect("gdrive")}>Connect Google Drive</button>
      </div>

      {!tools.length ? (
        <EmptyState title="No tools connected" description="Connect a tool to begin integrations." />
      ) : (
        <div className="stack">
          {tools.map((tool) => (
            <article key={tool.id} className="card">
              <h3>{tool.name || "Tool"}</h3>
              <p className="muted">Type: {tool.type || "-"}</p>
              <p className="muted">Status: {tool.status || "connected"}</p>
            </article>
          ))}
        </div>
      )}

      <Modal open={open} title="Connect Tool" onClose={() => setOpen(false)}>
        <div className="stack">
          <input className="inputControl" value={name} onChange={(event) => setName(event.target.value)} placeholder="Tool name" />
          <button className="button buttonGradient" onClick={handleConnect} disabled={!name.trim()}>
            Connect
          </button>
        </div>
      </Modal>
    </section>
  );
}
