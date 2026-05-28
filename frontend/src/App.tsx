import { useEffect, useState } from "react";
import { Workflow, api } from "./api";
import { ExecutionView } from "./components/ExecutionView";
import { WorkflowBuilder } from "./components/WorkflowBuilder";
import "./styles.css";

function App() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [selected, setSelected] = useState<Workflow | null>(null);
  const [newName, setNewName] = useState("Research → Email workflow");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listWorkflows().then((items) => {
      setWorkflows(items);
      setSelected(items[0] ?? null);
    }).catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, []);

  async function createWorkflow() {
    const workflow = await api.createWorkflow(newName);
    setWorkflows([workflow, ...workflows]);
    setSelected(workflow);
  }

  function handleWorkflowChange(workflow: Workflow) {
    setSelected(workflow);
    setWorkflows(workflows.map((item) => (item.id === workflow.id ? workflow : item)));
  }

  return (
    <main>
      <header>
        <div>
          <p className="eyebrow">Omniflow take-home</p>
          <h1>Mini AI Agent Workflow Builder</h1>
        </div>
        <div className="create-box">
          <input value={newName} onChange={(event) => setNewName(event.target.value)} />
          <button onClick={createWorkflow}>New workflow</button>
        </div>
      </header>

      {error && <p className="error">{error}</p>}

      <div className="layout">
        <aside className="panel sidebar">
          <h2>Workflows</h2>
          {workflows.map((workflow) => (
            <button
              key={workflow.id}
              className={selected?.id === workflow.id ? "selected" : ""}
              onClick={() => api.getWorkflow(workflow.id).then(setSelected)}
            >
              {workflow.name}
            </button>
          ))}
        </aside>

        <div className="main-column">
          <WorkflowBuilder workflow={selected} onChange={handleWorkflowChange} />
          <ExecutionView workflow={selected} />
        </div>
      </div>
    </main>
  );
}

export default App;
