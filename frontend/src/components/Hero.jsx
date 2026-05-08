import { Link } from "react-router-dom";
import { hasAuthSession } from "../services/session";

export default function Hero() {
  const getStartedPath = hasAuthSession() ? "/dashboard" : "/signup";

  return (
    <section className="hero">
      <div className="hero-content">
        <h1>
          Build your
          <span className="gradient-text"> AI Workforce</span>
        </h1>

        <p>
          Create, train and deploy AI employees that work for your company.
        </p>

        <div className="hero-buttons">
          <Link className="primary-btn" to={getStartedPath}>Get Started</Link>
          <Link className="secondary-btn" to="/login">View Demo</Link>
        </div>
      </div>
    </section>
  );
}
