import json
import os
import threading
from datetime import datetime
from typing import Any

import anthropic
import httpx
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..events import publish
from ..models import Execution, Step, StepResult
from .tools import TOOLS, execute_tool, openai_compatible_tools

STEP_SYSTEMS = {
    "research": "You are a research agent. Use web_search when the input requires facts not already provided. Return concise findings with sources when available.",
    "summarize": "You are a summarization agent. Preserve the important details and remove redundancy.",
    "draft": "You are a writing agent. Draft clear, useful text for the requested audience and purpose.",
    "classify": "You are a classification agent. Return the requested label and a short rationale.",
    "generate": "You are a generation agent. Produce the requested artifact using the provided context.",
}


def render_template(template: str, value: str, original_input: str) -> str:
    return template.replace("{{input}}", value).replace("{{original_input}}", original_input)


def extract_text(response) -> str:
    return "\n".join(block.text for block in response.content if block.type == "text").strip()


def serialize_content(content) -> list[dict]:
    return [block.to_dict() for block in content]


def resolve_provider(config: dict[str, Any]) -> str:
    return str(config.get("provider") or os.getenv("OMNIFLOW_LLM_PROVIDER") or "anthropic").lower()


def resolve_model(config: dict[str, Any], provider: str) -> str:
    configured_model = str(config.get("model") or "")
    if provider in {"dashscope", "bailian"}:
        default_model = os.getenv("OMNIFLOW_DASHSCOPE_MODEL", "qwen-plus")
        if configured_model and not configured_model.startswith("claude-"):
            return configured_model
        return default_model
    return configured_model or "claude-opus-4-7"


def run_anthropic_step(system: str, prompt: str, model: str) -> str:
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": prompt}]

    for _ in range(5):
        response = client.messages.create(
            model=model,
            max_tokens=16000,
            system=system,
            messages=messages,
            tools=TOOLS,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            cache_control={"type": "ephemeral"},
        )

        if response.stop_reason != "tool_use":
            return extract_text(response)

        messages.append({"role": "assistant", "content": serialize_content(response.content)})
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            try:
                result = execute_tool(block.name, block.input)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})
            except Exception as exc:
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(exc), "is_error": True})
        messages.append({"role": "user", "content": tool_results})

    raise RuntimeError("Step exceeded the maximum tool-use iterations")


def dashscope_chat_completion(api_key: str, base_url: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    with httpx.Client(timeout=60.0) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()


def parse_tool_arguments(arguments: Any) -> dict:
    if isinstance(arguments, dict):
        return arguments
    if not arguments:
        return {}
    return json.loads(str(arguments))


def run_dashscope_step(system: str, prompt: str, model: str) -> str:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("DASHSCOPE_API_KEY is required when using the dashscope provider")

    base_url = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]

    for _ in range(5):
        payload = {
            "model": model,
            "messages": messages,
            "tools": openai_compatible_tools(),
            "tool_choice": "auto",
            "max_tokens": 4000,
        }
        data = dashscope_chat_completion(api_key, base_url, payload)
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("DashScope returned no choices")
        message = choices[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
        content = message.get("content") or ""

        if not tool_calls:
            return content.strip()

        messages.append({
            "role": "assistant",
            "content": content,
            "tool_calls": tool_calls,
        })
        for tool_call in tool_calls:
            function = tool_call.get("function") or {}
            tool_name = function.get("name", "")
            try:
                tool_input = parse_tool_arguments(function.get("arguments"))
                result = execute_tool(tool_name, tool_input)
            except Exception as exc:
                result = f"Tool error: {exc}"
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.get("id"),
                "content": result,
            })

    raise RuntimeError("Step exceeded the maximum tool-use iterations")


def run_llm_step(step: Step, context: str, original_input: str) -> str:
    config = json.loads(step.config)
    prompt = render_template(config.get("prompt", "{{input}}"), context, original_input)
    if os.getenv("OMNIFLOW_MOCK_LLM") == "1":
        return f"[{step.type}] {prompt[:500]}"

    system = config.get("system") or STEP_SYSTEMS.get(step.type, "You are a helpful workflow agent.")
    provider = resolve_provider(config)
    model = resolve_model(config, provider)
    if provider == "anthropic":
        return run_anthropic_step(system, prompt, model)
    if provider in {"dashscope", "bailian"}:
        return run_dashscope_step(system, prompt, model)
    raise RuntimeError(f"Unsupported LLM provider: {provider}")


def update_result(db: Session, execution: Execution, result: StepResult, status: str, output: str | None = None, error: str | None = None) -> None:
    result.status = status
    result.output = output
    result.error = error
    now = datetime.utcnow()
    if status == "running":
        result.started_at = now
    if status in {"completed", "failed"}:
        result.finished_at = now
    db.commit()
    publish(
        execution.id,
        "step_update",
        {
            "execution_id": execution.id,
            "step_id": result.step_id,
            "status": result.status,
            "output": result.output,
            "error": result.error,
        },
    )


def run_execution(execution_id: str) -> None:
    db = SessionLocal()
    try:
        execution = db.get(Execution, execution_id)
        if execution is None:
            return
        steps = db.query(Step).filter(Step.workflow_id == execution.workflow_id).order_by(Step.position).all()
        execution.status = "running"
        db.commit()
        publish(execution.id, "execution_update", {"execution_id": execution.id, "status": execution.status})

        context = execution.input
        for step in steps:
            result = db.query(StepResult).filter_by(execution_id=execution.id, step_id=step.id).one()
            update_result(db, execution, result, "running")
            try:
                output = run_llm_step(step, context, execution.input)
                update_result(db, execution, result, "completed", output=output)
                context = output
            except Exception as exc:
                update_result(db, execution, result, "failed", error=str(exc))
                execution.status = "failed"
                db.commit()
                publish(execution.id, "execution_update", {"execution_id": execution.id, "status": execution.status})
                return

        execution.status = "completed"
        db.commit()
        publish(execution.id, "execution_update", {"execution_id": execution.id, "status": execution.status})
    finally:
        db.close()


def start_execution(execution_id: str) -> None:
    thread = threading.Thread(target=run_execution, args=(execution_id,), daemon=True)
    thread.start()


def retry_step(execution_id: str, step_id: str) -> None:
    db = SessionLocal()
    try:
        execution = db.get(Execution, execution_id)
        result = db.query(StepResult).filter_by(execution_id=execution_id, step_id=step_id).one_or_none()
        step = db.get(Step, step_id)
        if execution is None or result is None or step is None:
            return
        ordered = db.query(Step).filter(Step.workflow_id == execution.workflow_id, Step.position < step.position).order_by(Step.position.desc()).all()
        context = execution.input
        for previous_step in ordered:
            previous_result = db.query(StepResult).filter_by(execution_id=execution_id, step_id=previous_step.id).one_or_none()
            if previous_result and previous_result.output:
                context = previous_result.output
                break

        execution.status = "running"
        update_result(db, execution, result, "running", output=None, error=None)
        try:
            output = run_llm_step(step, context, execution.input)
            update_result(db, execution, result, "completed", output=output)
            execution.status = "completed"
            db.commit()
            publish(execution.id, "execution_update", {"execution_id": execution.id, "status": execution.status})
        except Exception as exc:
            update_result(db, execution, result, "failed", error=str(exc))
            execution.status = "failed"
            db.commit()
            publish(execution.id, "execution_update", {"execution_id": execution.id, "status": execution.status})
    finally:
        db.close()


def start_retry(execution_id: str, step_id: str) -> None:
    thread = threading.Thread(target=retry_step, args=(execution_id, step_id), daemon=True)
    thread.start()
