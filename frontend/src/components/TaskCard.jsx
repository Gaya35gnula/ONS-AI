export default function TaskCard({ task }) {
  return (
    <article className="card">
      <h3>{task.description || task.task_type || "Task"}</h3>
      <p className="muted">Assigned: {task.assigned_employee || task.assigned_employee_id || "Unassigned"}</p>
      <p className="muted">Status: {task.status || "unknown"}</p>
      <p className="muted">Time: {task.created_at || task.timestamp || "-"}</p>
    </article>
  );
}
