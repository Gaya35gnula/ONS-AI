import { Link } from "react-router-dom";
import "../styles/navbar.css";
import { hasAuthSession } from "../services/session";

export default function Navbar() {
  const getStartedPath = hasAuthSession() ? "/dashboard" : "/signup";

  return (
    <nav className="navbar">
      <div className="logo">
        ONS AI
      </div>

      <div className="nav-links">
        <a href="#">Platform</a>
        <a href="#">Docs</a>
        <a href="#">Pricing</a>
      </div>

      <div className="auth-buttons">
        <Link className="login-btn" to="/login">Login</Link>
        <Link className="signup-btn" to={getStartedPath}>Get Started</Link>
      </div>
    </nav>
  );
}
