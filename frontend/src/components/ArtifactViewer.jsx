import EmptyState from "./EmptyState";

export default function ArtifactViewer({ artifacts }) {
  if (!artifacts.length) {
    return <EmptyState title="No artifacts generated" description="Run a task to generate artifacts." />;
  }

  return (
    <div className="stack">
      {artifacts.map((artifact) => (
        <article key={artifact.id} className="card">
          <h3>{artifact.name || artifact.title || "Artifact"}</h3>
          <p className="muted">Type: {artifact.artifact_type || artifact.type || "file"}</p>
          <p className="muted">Created: {artifact.created_at || "-"}</p>
        </article>
      ))}
    </div>
  );
}
