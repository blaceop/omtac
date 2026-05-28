# DECISIONS

## What I built

I built a FastAPI + React workflow builder that supports creating persisted workflows, adding and reordering LLM-powered steps, executing workflows, seeing per-step execution state, and retrying failed steps. The backend stores workflows, steps, executions, and step results in SQLite. The frontend is intentionally simple: a workflow list, a step editor, and an execution panel with near-real-time updates over Server-Sent Events.

The AI integration supports Anthropic and Alibaba Cloud Bailian/DashScope. I kept the execution engine provider-neutral at the workflow layer and dispatch provider-specific API calls inside the step runner. For DashScope, I used the OpenAI-compatible chat completions API because it maps cleanly to the existing manual tool loop: model responses can request `web_search` or `calculator`, the backend executes the tool, and the result is fed back before storing the final step output.

Tool calling is implemented inside the agent loop. Each LLM step exposes `web_search` and `calculator`; Claude decides when to call a tool, the backend executes it, returns a `tool_result`, and the loop continues until Claude produces final text. This avoids making tool use a separate hardcoded workflow button.

## What I cut and why

I cut visual node/edge editing, auth, multi-user tenancy, deployment, test coverage, execution cancellation, and robust queueing. Those are important in production but distract from the assignment's core: data modeling, workflow execution state, chained LLM calls, and tool-use integration.

I also kept execution in a background thread instead of a durable worker. For a take-home app, this keeps the system locally runnable with minimal setup. In production, a process restart would lose in-flight executions, so I would replace this with a queue such as Celery/RQ/Temporal and make execution claims idempotent.

## One production change

I would move execution orchestration out of the API process into a durable worker system. Step execution should have leases, retry policies, cancellation, idempotency keys, and structured logs. The current database already separates `executions` and `step_results`, so it can evolve toward that design without changing the frontend API much.

## Where agent builders break down

Current AI agent builders often fail at the boundary between a demo flow and real operations: unclear state, brittle prompt chains, invisible tool decisions, and poor recovery when one step fails. This design addresses part of that by persisting each step result independently and making each step retriable. It also intentionally punts on richer debugging: a production system should store tool call traces, token usage, model request IDs, prompt versions, and intermediate messages so users can understand why an agent did what it did.

Another common breakdown is over-flexibility. Visual builders can make it easy to draw complex graphs but hard to reason about execution semantics. I chose a linear workflow because it makes output passing and retries understandable within the time box. Branches and parallelism would come later, after the state model is proven.

## AI coding tools used

I used Claude Code to plan the architecture, generate the initial FastAPI/React implementation, and write this decisions document. I used it as a pair programmer: first to decompose the assignment into backend/frontend/AI/doc work, then to fill in boilerplate and keep the implementation focused on the required evaluation criteria.
