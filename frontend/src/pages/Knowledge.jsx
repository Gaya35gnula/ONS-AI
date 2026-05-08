import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import Modal from "../components/Modal";
import { createKnowledge, deleteKnowledgeSource, fetchKnowledge } from "../services/api";

export default function Knowledge() {
  const [knowledge, setKnowledge] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [openType, setOpenType] = useState("");
  const [sourceName, setSourceName] = useState("");

  const load = async () => {
    try {
      setLoading(true);
      setError("");
      const rows = await fetchKnowledge();
      setKnowledge(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load knowledge.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitKnowledge = async () => {
    try {
      const value = sourceName.trim();
      if (!value) return;

      await createKnowledge({
        type: openType,
        source_uri: value,
      });
      setOpenType("");
      setSourceName("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create knowledge.");
    }
  };

  const removeSource = async (sourceId) => {
    try {
      await deleteKnowledgeSource(sourceId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to delete knowledge source.");
    }
  };

  const toDisplayName = (item) => {
    const raw = (item?.name || item?.source_uri || "").trim();
    if (!raw) return "Knowledge Source";
    const parts = raw.split("/");
    return parts[parts.length - 1] || raw;
  };

  if (loading) return <Loader label="Loading knowledge..." />;
  if (error) return <EmptyState title="Knowledge unavailable" description={error} />;

  return (
    <section className="stackLarge">
      <h2>Knowledge</h2>
      <p className="muted">Upload documents, connect data sources, and assign them to employees.</p>

      <div className="buttonRow">
        <button className="button" onClick={() => setOpenType("doc")}>Upload Document</button>
        <button className="button" onClick={() => setOpenType("url")}>Add URL Source</button>
        <button className="button" onClick={() => setOpenType("wiki")}>Add Connected Data</button>
        <Link className="button" to="/tools">Connect Tools</Link>
      </div>

      {!knowledge.length ? (
        <EmptyState title="No knowledge uploaded" description="Upload documents or add connected data sources to enable employee RAG context." />
      ) : (
        <div className="stack">
          {knowledge.map((item) => (
            <article key={item.id} className="card">
              <h3>{toDisplayName(item)}</h3>
              <p className="muted">Type: {item.type || "-"}</p>
              <p className="muted">Source: {item.source_uri || "-"}</p>
              <p className="muted">Added: {item.created_at || "-"}</p>
              <button className="button" onClick={() => removeSource(item.id)}>Delete</button>
            </article>
          ))}
        </div>
      )}

      <Modal open={Boolean(openType)} title={`Add ${openType || "knowledge"}`} onClose={() => setOpenType("") }>
        <div className="stack">
          <input
            className="inputControl"
            value={sourceName}
            onChange={(event) => setSourceName(event.target.value)}
            placeholder={openType === "url" ? "https://example.com/source" : "Source name (e.g. Financial Reports)"}
          />
          <button className="button buttonGradient" onClick={submitKnowledge} disabled={!sourceName.trim()}>
            Save Knowledge
          </button>
        </div>
      </Modal>
    </section>
  );
}
