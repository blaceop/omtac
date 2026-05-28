import { Step, StepType, Workflow, api } from "../api";

const STEP_TYPES: StepType[] = ["research", "summarize", "draft", "classify", "generate"];

const DEFAULT_PROMPTS: Record<StepType, string> = {
  research: "Research this topic using tools if helpful:\n\n{{input}}",
  summarize: "Summarize the following into concise bullets:\n\n{{input}}",
  draft: "Draft an email based on this context:\n\n{{input}}",
  classify: "Classify the following and explain briefly:\n\n{{input}}",
  generate: "Generate the requested output from this context:\n\n{{input}}",
};

const DEFAULT_PROVIDER = import.meta.env.VITE_DEFAULT_LLM_PROVIDER ?? "dashscope";
const DEFAULT_MODEL = import.meta.env.VITE_DEFAULT_LLM_MODEL ?? "qwen-plus";

export function WorkflowBuilder({ workflow, onChange }: { workflow: Workflow | null; onChange: (workflow: Workflow) => void }) {
  if (!workflow) {
    return <section className="panel muted">Create or select a workflow to start.</section>;
  }

  async function addStep(type: StepType) {
    const step = await api.addStep(workflow!.id, {
      type,
      name: type[0].toUpperCase() + type.slice(1),
      config: { prompt: DEFAULT_PROMPTS[type], provider: DEFAULT_PROVIDER, model: DEFAULT_MODEL },
    });
    onChange({ ...workflow!, steps: [...workflow!.steps, step] });
  }

  async function updateStep(step: Step, patch: Partial<Step>) {
    const updated = await api.updateStep(workflow!.id, step.id, patch);
    onChange({ ...workflow!, steps: workflow!.steps.map((item) => (item.id === step.id ? updated : item)) });
  }

  async function deleteStep(stepId: string) {
    await api.deleteStep(workflow!.id, stepId);
    onChange({ ...workflow!, steps: workflow!.steps.filter((step) => step.id !== stepId).map((step, position) => ({ ...step, position })) });
  }

  async function moveStep(index: number, delta: number) {
    const next = [...workflow!.steps];
    const target = index + delta;
    if (target < 0 || target >= next.length) return;
    [next[index], next[target]] = [next[target], next[index]];
    const updated = await api.reorderSteps(workflow!.id, next.map((step) => step.id));
    onChange(updated);
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <h2>{workflow.name}</h2>
        <select onChange={(event) => addStep(event.target.value as StepType)} value="">
          <option value="" disabled>Add step</option>
          {STEP_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
        </select>
      </div>

      {workflow.steps.length === 0 && <p className="muted">No steps yet. Add research, summarize, or draft steps.</p>}

      <div className="steps">
        {workflow.steps.map((step, index) => (
          <div className="step-card" key={step.id}>
            <div className="step-title">
              <span className="badge">{index + 1}</span>
              <input value={step.name} onChange={(event) => updateStep(step, { name: event.target.value })} />
              <select value={step.type} onChange={(event) => updateStep(step, { type: event.target.value as StepType })}>
                {STEP_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
              </select>
            </div>
            <textarea
              value={step.config.prompt}
              onChange={(event) => updateStep(step, { config: { ...step.config, prompt: event.target.value } })}
              rows={6}
            />
            <div className="row-actions">
              <button onClick={() => moveStep(index, -1)} disabled={index === 0}>Up</button>
              <button onClick={() => moveStep(index, 1)} disabled={index === workflow.steps.length - 1}>Down</button>
              <button className="danger" onClick={() => deleteStep(step.id)}>Delete</button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
