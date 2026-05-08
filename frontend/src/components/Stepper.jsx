export default function Stepper({ step }) {
  const steps = [
    { id: 0, label: "Company" },
    { id: 1, label: "Employee" },
    { id: 2, label: "Tools" },
    { id: 3, label: "Permissions" },
    { id: 4, label: "Review" }
  ];

  return (
    <div className="stepper">
      {steps.map((s) => (
        <div
          key={s.id}
          className={`step ${step === s.id ? "active" : ""} ${step > s.id ? "completed" : ""}`}
        >
          <div className="step-circle">{s.id + 1}</div>
          <div className="step-label">{s.label}</div>
        </div>
      ))}
    </div>
  );
}
