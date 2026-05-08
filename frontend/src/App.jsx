import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Dashboard from "./pages/Dashboard";
import Employees from "./pages/Employees";
import CreateEmployee from "./pages/CreateEmployee";
import EmployeeWorkspace from "./pages/EmployeeWorkspace";
import ChatEmployee from "./pages/ChatEmployee";
import NotificationPrompt from "./components/NotificationPrompt";
import AppLayout from "./components/AppLayout";
import Tasks from "./pages/Tasks";
import Knowledge from "./pages/Knowledge";
import Tools from "./pages/Tools";
import Logs from "./pages/Logs";
import Approvals from "./pages/Approvals";
import Billing from "./pages/Billing";
import Settings from "./pages/Settings";
import ToolConfigurationPage from "./components/ToolConfigurationPage";
import ToolDefaultsForm from "./components/ToolDefaultsForm";
import { hasAuthSession } from "./services/session";

import "./styles/global.css";
import "./styles/cards.css";
import "./styles/notifications.css";
import "./styles/buttons.css";

function ProtectedRoute({ children }) {
  if (!hasAuthSession()) {
    return <Navigate to="/login" replace />;
  }
  return <AppLayout>{children}</AppLayout>;
}

function PublicOnlyRoute({ children }) {
  if (hasAuthSession()) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <NotificationPrompt />
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/home" element={<Landing />} />
        <Route
          path="/login"
          element={(
            <PublicOnlyRoute>
              <Login />
            </PublicOnlyRoute>
          )}
        />
        <Route
          path="/signup"
          element={(
            <PublicOnlyRoute>
              <Signup />
            </PublicOnlyRoute>
          )}
        />
        <Route
          path="/dashboard"
          element={(
            <ProtectedRoute>
              <Dashboard />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/employees"
          element={(
            <ProtectedRoute>
              <Employees />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/employees/create"
          element={(
            <ProtectedRoute>
              <CreateEmployee />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/employees/:id"
          element={(
            <ProtectedRoute>
              <EmployeeWorkspace />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/chat/:employeeId"
          element={(
            <ProtectedRoute>
              <ChatEmployee />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/tasks"
          element={(
            <ProtectedRoute>
              <Tasks />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/knowledge"
          element={(
            <ProtectedRoute>
              <Knowledge />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/tools"
          element={(
            <ProtectedRoute>
              <Tools />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/tools/configure"
          element={(
            <ProtectedRoute>
              <ToolConfigurationPage />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/tools/:connectorId/defaults"
          element={(
            <ProtectedRoute>
              <ToolDefaultsForm />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/logs"
          element={(
            <ProtectedRoute>
              <Logs />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/approvals"
          element={(
            <ProtectedRoute>
              <Approvals />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/billing"
          element={(
            <ProtectedRoute>
              <Billing />
            </ProtectedRoute>
          )}
        />
        <Route
          path="/settings"
          element={(
            <ProtectedRoute>
              <Settings />
            </ProtectedRoute>
          )}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
