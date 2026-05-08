import Navbar from "../components/Navbar";
import Hero from "../components/Hero";
import AINetwork from "../components/AINetwork";
import "../styles/landing.css";

export default function Landing() {
  return (
    <div className="landing">
      <AINetwork />

      <Navbar />
      <Hero />

      <section className="features">
        <h2>AI employees that actually work</h2>

        <div className="feature-grid">
          <div className="feature-card">
            <h3>Create AI Employees</h3>
            <p>Build AI workers trained with your company knowledge.</p>
          </div>

          <div className="feature-card">
            <h3>Automate Work</h3>
            <p>Let AI analyze data, generate reports, and collaborate.</p>
          </div>

          <div className="feature-card">
            <h3>Full Transparency</h3>
            <p>Track every action your AI workforce performs.</p>
          </div>
        </div>
      </section>

      <section className="how-it-works">
        <h2>How It Works</h2>
        <div className="how-grid">
          <div className="how-card">
            <h3>1. Create</h3>
            <p>Define employees, roles, and capabilities.</p>
          </div>
          <div className="how-card">
            <h3>2. Train</h3>
            <p>Attach tools and company knowledge sources.</p>
          </div>
          <div className="how-card">
            <h3>3. Deploy</h3>
            <p>Run tasks and monitor outputs in real-time.</p>
          </div>
        </div>
      </section>

      <section className="cta-section">
        <h2>Launch your AI workforce today</h2>
        <p>Move from manual workflows to intelligent execution.</p>
        <button className="primary-btn">Get Started</button>
      </section>

      <footer className="landing-footer">© 2026 ONS AI. All rights reserved.</footer>
    </div>
  );
}
