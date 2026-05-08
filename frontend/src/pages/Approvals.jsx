import { useEffect, useMemo, useState } from "react";

import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import {
  decideApproval,
  fetchApprovals,
  fetchEmployeeToolExecutions,
  fetchEmployees,
  retryExecution,
} from "../services/api";

export default function Approvals() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [approvals, setApprovals] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [busyApprovalId, setBusyApprovalId] = useState("");
  const [retryingExecutionId, setRetryingExecutionId] = useState("");

  const pendingApprovals = useMemo(
    () => approvals.filter((item) => String(item.status || "").toLowerCase() === "pending"),
    [approvals],
  );

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [employees, approvalRows] = await Promise.all([
        fetchEmployees(),
        fetchApprovals(),
      ]);
      setApprovals(Array.isArray(approvalRows) ? approvalRows : []);

      const employeeRows = Array.isArray(employees) ? employees : [];
      const executionResponses = await Promise.all(
        employeeRows.slice(0, 10).map(async (employee) => {
          try {
            const payload = await fetchEmployeeToolExecutions(employee.id);
            return payload?.logs || [];
          } catch {
            return [];
          }
        }),
      );
      const flattened = executionResponses.flat();
      flattened.sort((a, b) => {
        const aTime = Date.parse(a.created_at || "") || 0;
        const bTime = Date.parse(b.created_at || "") || 0;
        return bTime - aTime;
      });
      setExecutions(flattened.slice(0, 100));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load approvals");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function handleApproval(approvalId, decision) {
    try {
      setBusyApprovalId(approvalId);
      await decideApproval(approvalId, decision);
      await loadData();
    } catch (decisionError) {
      setError(decisionError instanceof Error ? decisionError.message : "Unable to submit decision");
    } finally {
      setBusyApprovalId("");
    }
  }

  async function handleRetry(executionId) {
    try {
      setRetryingExecutionId(executionId);
      await retryExecution(executionId, "Manual retry from control panel");
      await loadData();
    } catch (retryError) {
      setError(retryError instanceof Error ? retryError.message : "Retry failed");
    } finally {
      setRetryingExecutionId("");
    }
  }

  if (loading) return <Loader label="Loading approvals..." />;
  if (error) return <EmptyState title="Control panel unavailable" description={error} />;

  return (
    <section className="stackLarge">
      <h2>Approvals</h2>

      <div className="stack">
        {pendingApprovals.length === 0 ? (
          <EmptyState title="No pending approvals" description="Risky actions waiting for approval will show here." />
        ) : (
          pendingApprovals.map((approval) => (
            <article className="card" key={approval.id}>
              <h3>Action: {approval.action_name || approval.operation || "Tool Action"}</h3>
              <p className="muted">Tool: {approval.tool_name || approval.tool_key || "-"}</p>
              <p className="muted">Status: {approval.status}</p>
              <pre className="jsonBlock">{JSON.stringify(approval.request_payload || approval.parameters || {}, null, 2)}</pre>
              <div className="buttonRow">
                <button
                  className="button buttonGradient"
                  type="button"
                  disabled={busyApprovalId === approval.id}
                  onClick={() => handleApproval(approval.id, "approve")}
                >
                  Approve
                </button>
                <button
                  className="button"
                  type="button"
                  disabled={busyApprovalId === approval.id}
                  onClick={() => handleApproval(approval.id, "reject")}
                >
                  Reject
                </button>
              </div>
            </article>
          ))
        )}
      </div>

      <h2>Execution Timeline</h2>
      <div className="stack">
        {!executions.length ? (
          <EmptyState title="No execution timeline yet" description="Tool execution steps will appear here." />
        ) : (
          executions.map((entry) => {
            const failed = String(entry.execution_status || "").toLowerCase() === "failed";
            const pendingApproval = String(entry.execution_status || "").toLowerCase() === "approval_required"
              || String(entry.execution_status || "").toLowerCase() === "pending_approval";
            return (
              <article className="card" key={entry.id}>
                <h3>
                  {entry.tool_key || "tool"} → {entry.action_name || "action"}
                </h3>
                <p className="muted">Step status: {entry.execution_status || "-"}</p>
                <p className="muted">Time: {entry.created_at || "-"}</p>
                {entry.error_message ? (
                  <div>
                    <p>Error: {entry.error_message}</p>
                    <p className="muted">Reason: {entry.error_category || "unknown"}</p>
                  </div>
                ) : null}
                <pre className="jsonBlock">{JSON.stringify(entry.response_payload || {}, null, 2)}</pre>

                {failed ? (
                  <div className="buttonRow">
                    <button
                      className="button buttonGradient"
                      type="button"
                      disabled={retryingExecutionId === entry.id}
                      onClick={() => handleRetry(entry.id)}
                    >
                      {retryingExecutionId === entry.id ? "Retrying..." : "Retry"}
                    </button>
                  </div>
                ) : null}

                {pendingApproval ? <p className="muted">Waiting for approval decision.</p> : null}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
