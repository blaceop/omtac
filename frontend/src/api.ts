export type StepType = "research" | "summarize" | "draft" | "classify" | "generate";

export type Step = {
  id: string;
  type: StepType;
  name: string;
  position: number;
  config: { prompt: string; system?: string; model?: string; provider?: string };
};

export type Workflow = {
  id: string;
  name: string;
  steps: Step[];
};

export type StepResult = {
  id: string;
  execution_id: string;
  step_id: string;
  status: string;
  output: string | null;
  error: string | null;
};

export type Execution = {
  id: string;
  workflow_id: string;
  status: string;
  input: string;
  step_results: StepResult[];
};

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || response.statusText);
  }
  return response.json();
}

export const api = {
  listWorkflows: () => request<Workflow[]>("/workflows"),
  createWorkflow: (name: string) => request<Workflow>("/workflows", { method: "POST", body: JSON.stringify({ name }) }),
  getWorkflow: (id: string) => request<Workflow>(`/workflows/${id}`),
  addStep: (workflowId: string, step: Omit<Step, "id" | "position">) => request<Step>(`/workflows/${workflowId}/steps`, { method: "POST", body: JSON.stringify(step) }),
  updateStep: (workflowId: string, stepId: string, step: Partial<Omit<Step, "id">>) => request<Step>(`/workflows/${workflowId}/steps/${stepId}`, { method: "PUT", body: JSON.stringify(step) }),
  deleteStep: (workflowId: string, stepId: string) => request<{ ok: boolean }>(`/workflows/${workflowId}/steps/${stepId}`, { method: "DELETE" }),
  reorderSteps: (workflowId: string, order: string[]) => request<Workflow>(`/workflows/${workflowId}/steps/reorder`, { method: "POST", body: JSON.stringify({ order }) }),
  executeWorkflow: (workflowId: string, input: string) => request<Execution>(`/workflows/${workflowId}/execute`, { method: "POST", body: JSON.stringify({ input }) }),
  getExecution: (id: string) => request<Execution>(`/executions/${id}`),
  retryStep: (executionId: string, stepId: string) => request<Execution>(`/executions/${executionId}/steps/${stepId}/retry`, { method: "POST" }),
  streamUrl: (executionId: string) => `${API_BASE}/executions/${executionId}/stream`,
};
