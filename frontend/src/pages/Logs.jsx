import { useEffect, useState } from "react";

import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import { fetchLogs } from "../services/api";

export default function Logs() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true);
        setError("");
        const rows = await fetchLogs();
        setLogs(Array.isArray(rows) ? rows : []);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load logs.");
      } finally {
        setLoading(false);
      }
    };

    load();
  }, []);

  if (loading) return <Loader label="Loading logs..." />;
  if (error) return <EmptyState title="Logs unavailable" description={error} />;
  if (!logs.length) {
    return <EmptyState title="No logs recorded" description="Task executions, tool calls, delegations, and errors will appear here." />;
  }

  return (
    <section className="stackLarge">
      <h2>Logs</h2>
      <div className="stack">
        {logs.map((log) => (
          <article key={log.id} className="card">
            <h3>{log.message || log.event || "System Log"}</h3>
            <p className="muted">Type: {log.type || log.category || "activity"}</p>
            <p className="muted">Status: {log.status || "-"}</p>
            <p className="muted">Timestamp: {log.created_at || log.timestamp || "-"}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
