import { Navigate, Route, Routes } from "react-router-dom";

import Billing from "./pages/Billing";
import CreateEmployee from "./pages/CreateEmployee";
import EmployeeWorkspace from "./pages/EmployeeWorkspace";
import Employees from "./pages/Employees";
import Landing from "./pages/Landing";
import Logs from "./pages/Logs";
import Home from "./pages/Home";
import Knowledge from "./pages/Knowledge";
import Settings from "./pages/Settings";
import Tasks from "./pages/Tasks";
import Tools from "./pages/Tools";

export default function AppRouter() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/home" element={<Home />} />
      <Route path="/employees" element={<Employees />} />
      <Route path="/employees/create" element={<CreateEmployee />} />
      <Route path="/employees/:employeeId" element={<EmployeeWorkspace />} />
      <Route path="/tasks" element={<Tasks />} />
      <Route path="/knowledge" element={<Knowledge />} />
      <Route path="/tools" element={<Tools />} />
      <Route path="/logs" element={<Logs />} />
      <Route path="/billing" element={<Billing />} />
      <Route path="/settings" element={<Settings />} />
      <Route path="*" element={<Navigate to="/home" replace />} />
    </Routes>
  );
}
