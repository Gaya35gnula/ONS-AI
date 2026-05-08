import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import { createTask, fetchArtifacts, fetchEmployees, fetchTasks } from "../services/api";

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [tasks, setTasks] = useState([]);
  const [reports, setReports] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  const examples = [
    "Analyze financial performance",
    "Check warehouse inventory",
    "Generate sales report",
    "Summarize customer support data",
  ];

  const load = async () => {
    try {
      setLoading(true);
      setError("");
      const [taskRows, artifactRows, employeeRows] = await Promise.all([fetchTasks(), fetchArtifacts(), fetchEmployees()]);
      setTasks(Array.isArray(taskRows) ? taskRows : []);
      setReports(Array.isArray(artifactRows) ? artifactRows : []);
      setEmployees(Array.isArray(employeeRows) ? employeeRows : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load workspace data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleRun = async () => {
    if (!prompt.trim()) return;
    const firstEmployeeId = employees[0]?.id;
    if (!firstEmployeeId) {
      setError("Create at least one employee before running tasks.");
      return;
    }
    try {
      setRunning(true);
      await createTask({
        title: prompt,
        description: prompt,
        employee_id: firstEmployeeId,
      });
      setPrompt("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create task.");
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <Loader label="Loading command center..." />;
  if (error) return <EmptyState title="Workspace unavailable" description={error} />;

  if (!employees.length) {
    return (
      <section className="stackLarge">
        <article className="card stack">
          <h1>Welcome to ONS AI</h1>
          <p className="muted">Create your first AI employee to start automating work.</p>
          <div className="buttonRow">
            <Link className="button buttonGradient" to="/employees/create">
              Create Employee
            </Link>
          </div>
        </article>

        <article className="card stack">
          <h3>Getting Started</h3>
          <ol className="onboardingSteps">
            <li>Step 1: Create your first AI employee</li>
            <li>Step 2: Connect tools</li>
            <li>Step 3: Assign first task</li>
          </ol>
        </article>
      </section>
    );
  }

  const latestTaskByEmployee = new Map();
  tasks.forEach((task) => {
    if (!latestTaskByEmployee.has(task.employee_id)) {
      latestTaskByEmployee.set(task.employee_id, task);
    }
  });

  const activeTasks = tasks.filter((task) => ["pending", "planning", "running", "working"].includes(task.status));

  return (
    <section className="stackLarge">
      <section className="stack">
        <h2>Your AI Workforce</h2>
        <div className="gridCards">
          {employees.map((employee) => {
            const lastTask = latestTaskByEmployee.get(employee.id);
            return (
              <article key={employee.id} className="card">
                <h3>{employee.name || employee.role || "AI Employee"}</h3>
                <p className="muted">Status: {employee.status || "-"}</p>
                <p className="muted">Last task: {lastTask?.title || lastTask?.description || "No tasks yet"}</p>
                <Link className="button buttonGhost" to={`/employees/${employee.id}`}>
                  Open Workspace
                </Link>
              </article>
            );
          })}
        </div>
      </section>

      <div className="homeHero">
        <h1>What should your AI workforce do?</h1>
        <div className="taskComposer">
          <textarea
            className="textArea"
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            placeholder="Describe a task for your AI workforce..."
          />
          <button className="button buttonGradient" onClick={handleRun} disabled={running || !prompt.trim()}>
            {running ? "Running..." : "Run Task"}
          </button>
        </div>
        <div className="chipsWrap">
          {examples.map((item) => (
            <button key={item} className="chip" onClick={() => setPrompt(item)}>
              {item}
            </button>
          ))}
        </div>
      </div>

      <div className="twoCol">
        <section>
          <h2>Active Tasks</h2>
          {!activeTasks.length ? (
            <EmptyState title="No active tasks" description="Assign a task to any employee to begin." />
          ) : (
            <div className="stack">
              {activeTasks.slice(0, 5).map((task) => (
                <article key={task.id} className="card">
                  <h3>{task.title || task.description || task.task_type || "Task"}</h3>
                  <p className="muted">Status: {task.status || "-"}</p>
                </article>
              ))}
            </div>
          )}
        </section>

        <section>
          <h2>Recent Reports</h2>
          {!reports.length ? (
            <EmptyState title="No reports yet." description="Reports appear after task execution." />
          ) : (
            <div className="stack">
              {reports.slice(0, 5).map((report) => (
                <article key={report.id} className="card">
                  <h3>{report.name || report.title || "Report"}</h3>
                  <p className="muted">Type: {report.artifact_type || report.type || "artifact"}</p>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </section>
  );
}
