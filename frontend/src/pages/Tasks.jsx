import { useEffect, useState } from "react";

import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import TaskCard from "../components/TaskCard";
import { controlAgentTask, fetchAgentTasks, fetchTasks } from "../services/api";

export default function Tasks() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [agentTasks, setAgentTasks] = useState([]);
  const [busyTaskId, setBusyTaskId] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true);
        setError("");
        const [data, runtimeTasks] = await Promise.all([
          fetchTasks(),
          fetchAgentTasks(),
        ]);
        setTasks(Array.isArray(data) ? data : []);
        setAgentTasks(Array.isArray(runtimeTasks) ? runtimeTasks : []);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load tasks.");
      } finally {
        setLoading(false);
      }
    };

    load();
  }, []);

  const refreshAgentTasks = async () => {
    const runtimeTasks = await fetchAgentTasks();
    setAgentTasks(Array.isArray(runtimeTasks) ? runtimeTasks : []);
  };

  const handleControl = async (taskId, action) => {
    try {
      setBusyTaskId(taskId);
      await controlAgentTask(taskId, action);
      await refreshAgentTasks();
    } catch (controlError) {
      setError(controlError instanceof Error ? controlError.message : "Task control failed");
    } finally {
      setBusyTaskId("");
    }
  };

  if (loading) return <Loader label="Loading tasks..." />;
  if (error) return <EmptyState title="Failed to load tasks" description={error} />;
  if (!tasks.length) return <EmptyState title="No tasks executed yet" description="Tasks will appear here once created." />;

  const active = tasks.filter((task) => ["queued", "running", "pending"].includes(task.status));
  const completed = tasks.filter((task) => ["completed", "success", "done"].includes(task.status));
  const failed = tasks.filter((task) => ["failed", "error", "aborted"].includes(task.status));

  return (
    <section className="stackLarge">
      <h2>Tasks</h2>

      <div className="stack">
        <h3>Task Control Panel</h3>
        {!agentTasks.length ? (
          <EmptyState title="No runtime tasks" description="Scheduled runtime tasks will appear here." />
        ) : (
          agentTasks.map((task) => (
            <article key={task.id} className="card">
              <h3>{task.title || "Runtime task"}</h3>
              <p className="muted">Status: {task.status || "-"}</p>
              <p className="muted">Schedule: {task.schedule || "-"}</p>
              <div className="buttonRow">
                <button
                  type="button"
                  className="button"
                  disabled={busyTaskId === task.id || task.status === "paused"}
                  onClick={() => handleControl(task.id, "pause")}
                >
                  Pause
                </button>
                <button
                  type="button"
                  className="button buttonGradient"
                  disabled={busyTaskId === task.id || task.status === "running"}
                  onClick={() => handleControl(task.id, "resume")}
                >
                  Resume
                </button>
                <button
                  type="button"
                  className="button"
                  disabled={busyTaskId === task.id || task.status === "stopped"}
                  onClick={() => handleControl(task.id, "stop")}
                >
                  Stop
                </button>
              </div>
            </article>
          ))
        )}
      </div>

      <div className="stack">
        <h3>Active Tasks</h3>
        {active.length ? active.map((task) => <TaskCard key={task.id} task={task} />) : <EmptyState title="No active tasks" description="Active tasks will appear here." />}
      </div>

      <div className="stack">
        <h3>Completed Tasks</h3>
        {completed.length ? completed.map((task) => <TaskCard key={task.id} task={task} />) : <EmptyState title="No completed tasks" description="Completed tasks will appear here." />}
      </div>

      <div className="stack">
        <h3>Failed Tasks</h3>
        {failed.length ? failed.map((task) => <TaskCard key={task.id} task={task} />) : <EmptyState title="No failed tasks" description="Failed tasks will appear here." />}
      </div>
    </section>
  );
}
