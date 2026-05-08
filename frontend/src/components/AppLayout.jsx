import Sidebar from "./Sidebar";
import "../styles/app-layout.css";

/**
 * Main application layout with fixed sidebar
 * Applied to all authenticated pages
 */
export default function AppLayout({ children }) {
  return (
    <div className="app-layout">
      <Sidebar />
      <div className="app-content">
        {children}
      </div>
    </div>
  );
}
