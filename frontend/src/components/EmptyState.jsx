import { useNavigate } from "react-router-dom";

export default function EmptyState({ title, description, actionLabel, onAction }) {
  const navigate = useNavigate();
  const resolvedTitle = title || "No AI employees yet";
  const resolvedDescription = description || "Create your first AI employee to start building your workforce.";
  const resolvedActionLabel = actionLabel || "Create Employee";
  const resolvedAction = onAction || (() => navigate("/employees/create"));
  const showActionButton = Boolean(actionLabel) || (!title && !description);

  return (
    <div className="emptyState">
      <h2>{resolvedTitle}</h2>
      <p>{resolvedDescription}</p>
      {showActionButton ? (
        <button className="button" onClick={resolvedAction}>
          {resolvedActionLabel}
        </button>
      ) : null}
    </div>
  );
}
