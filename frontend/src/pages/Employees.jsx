import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import EmployeeCard from "../components/EmployeeCard";
import EmptyState from "../components/EmptyState";
import Loader from "../components/Loader";
import { fetchEmployees } from "../services/api";

export default function Employees() {
  const navigate = useNavigate();
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const loadEmployees = async () => {
      try {
        setLoading(true);
        setError("");
        const data = await fetchEmployees();
        setEmployees(Array.isArray(data) ? data : []);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load employees.");
      } finally {
        setLoading(false);
      }
    };

    loadEmployees();
  }, []);

  if (loading) return <Loader label="Loading employees..." />;
  if (error) return <EmptyState title="Failed to load employees" description={error} />;
  if (employees.length === 0) {
    return (
      <EmptyState
        title="No employees created yet"
        description="Create your first AI employee to begin."
        actionLabel="Create Employee"
        onAction={() => navigate("/employees/create")}
      />
    );
  }

  return (
    <section className="stack">
      <div className="pageHeader">
        <h2>Employees</h2>
        <Link className="button buttonGradient" to="/employees/create">
          Create Employee
        </Link>
      </div>
      <div className="stack">
        {employees.map((employee) => (
          <EmployeeCard key={employee.id} employee={employee} />
        ))}
      </div>
    </section>
  );
}
