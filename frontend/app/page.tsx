import styles from "./page.module.css";

type HealthResponse = {
  status?: string;
};

async function getBackendStatus(): Promise<string> {
  try {
    const response = await fetch("http://localhost:8000/health", {
      cache: "no-store",
    });

    if (!response.ok) {
      return "offline";
    }

    const payload = (await response.json()) as HealthResponse;
    return payload.status ?? "unknown";
  } catch {
    return "unreachable";
  }
}

export default async function Home() {
  const backendStatus = await getBackendStatus();

  return (
    <main className={styles.container}>
      <h1 className={styles.title}>AI Workforce Platform</h1>
      <p className={styles.status}>Backend status: {backendStatus}</p>
    </main>
  );
}
