import { useEffect, useMemo, useState } from "react";
import { Execution, Workflow, api } from "../api";

export function ExecutionView({ workflow }: { workflow: Workflow | null }) {
  const [input, setInput] = useState("Research Anthropic Claude and draft a concise outreach email.");
  const [execution, setExecution] = useState<Execution | null>(null);
  const [error, setError] = useState<string | null>(null);

  const resultsByStep = useMemo(() => {
    const map = new Map<string, Execution["step_results"][number]>();
    execution?.step_results.forEach((result) => map.set(result.step_id, result));
    return map;
  }, [execution]);

  useEffect(() => {
    if (!execution) return;
    const source = new EventSource(api.streamUrl(execution.id));
    source.addEventListener("step_update", () => api.getExecution(execution.id).then(setExecution));
    source.addEventListener("execution_update", () => api.getExecution(execution.id).then(setExecution));
    source.onerror = () => source.close();
    return () => source.close();
  }, [execution?.id]);

  async function run() {
    if (!workflow) return;
    setError(null);
    try {
      const created = await api.executeWorkflow(workflow.id, input);
      setExecution(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function retry(stepId: string) {
    if (!execution) return;
    const updated = await api.retryStep(execution.id, stepId);
    setExecution(updated);
  }

  return (
    <section className="panel">
      <h2>Execution</h2>
      <textarea value={input} onChange={(event) => setInput(event.target.value)} rows={4} />
      <button onClick={run} disabled={!workflow || workflow.steps.length === 0}>Run workflow</button>
      {error && <p className="error">{error}</p>}
      {execution && <p>Status: <strong>{execution.status}</strong></p>}

      <div className="results">
        {workflow?.steps.map((step) => {
          const result = resultsByStep.get(step.id);
          return (
            <div className="result-card" key={step.id}>
              <div className="result-header">
                <h3>{step.name}</h3>
                <span className={`status ${result?.status || "pending"}`}>{result?.status || "not started"}</span>
              </div>
              {result?.error && <pre className="error-box">{result.error}</pre>}
              {result?.output && <pre>{result.output}</pre>}
              {result?.status === "failed" && <button onClick={() => retry(step.id)}>Retry step</button>}
            </div>
          );
        })}
      </div>
    </section>
  );
}
