import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function authHeaders() {
  const token = localStorage.getItem("onsai_access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...authHeaders(), ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const d = await res.json().catch(() => null);
    throw new Error(d?.detail || `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

const PLANS = [
  {
    id: "free",
    name: "Free",
    price: "$0/mo",
    features: ["1 AI employee", "5 tool connections", "100 tasks/mo", "Community support"],
  },
  {
    id: "pro",
    name: "Pro",
    price: "$49/mo",
    features: ["10 AI employees", "Unlimited tools", "Unlimited tasks", "Priority support", "Advanced analytics"],
    highlight: true,
  },
  {
    id: "enterprise",
    name: "Enterprise",
    price: "Custom",
    features: ["Unlimited AI employees", "Custom integrations", "Dedicated support", "SLA", "On-premise option"],
  },
];

export default function Billing() {
  const [subscription, setSubscription] = useState(null);
  const [loading, setLoading] = useState(true);
  const [upgrading, setUpgrading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("success")) {
      setError("");
      window.history.replaceState({}, "", "/billing");
    }
    loadSubscription();
  }, []);

  async function loadSubscription() {
    try {
      const data = await apiFetch("/api/billing/subscription");
      setSubscription(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpgrade() {
    setUpgrading(true);
    setError("");
    try {
      const data = await apiFetch("/api/billing/create-checkout-session", { method: "POST" });
      if (data?.checkout_url) {
        window.location.href = data.checkout_url;
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setUpgrading(false);
    }
  }

  const currentPlan = subscription?.plan || "free";

  return (
    <section className="stackLarge">
      <h2>Billing</h2>

      {error && <p style={{ color: "red" }}>{error}</p>}

      {/* Current plan badge */}
      {!loading && subscription && (
        <article className="card">
          <h3>Current Plan</h3>
          <p>
            You are on the <strong style={{ textTransform: "capitalize" }}>{currentPlan}</strong> plan.
            {subscription.status && subscription.status !== "free" && (
              <> &nbsp;<span style={{ color: subscription.status === "active" ? "green" : "orange" }}>({subscription.status})</span></>
            )}
          </p>
        </article>
      )}

      {/* Plan cards */}
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        {PLANS.map((plan) => (
          <article
            key={plan.id}
            className="card"
            style={{
              flex: "1 1 220px",
              border: plan.highlight ? "2px solid #6c63ff" : undefined,
              position: "relative",
            }}
          >
            {plan.highlight && (
              <span style={{ position: "absolute", top: -10, left: 16, background: "#6c63ff", color: "#fff", padding: "2px 10px", borderRadius: 12, fontSize: 12 }}>
                Most popular
              </span>
            )}
            <h3>{plan.name}</h3>
            <p style={{ fontSize: 24, fontWeight: 700 }}>{plan.price}</p>
            <ul style={{ paddingLeft: 18, marginBottom: 16 }}>
              {plan.features.map((f) => <li key={f}>{f}</li>)}
            </ul>
            {plan.id === "free" && currentPlan === "free" && (
              <button disabled style={{ opacity: 0.5 }}>Current plan</button>
            )}
            {plan.id === "pro" && currentPlan !== "pro" && (
              <button
                className="button buttonGradient"
                onClick={handleUpgrade}
                disabled={upgrading}
              >
                {upgrading ? "Redirecting…" : "Upgrade to Pro"}
              </button>
            )}
            {plan.id === "pro" && currentPlan === "pro" && (
              <button disabled style={{ opacity: 0.5 }}>Current plan</button>
            )}
            {plan.id === "enterprise" && (
              <button onClick={() => window.open("mailto:sales@onsai.io", "_blank")}>
                Contact Sales
              </button>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
