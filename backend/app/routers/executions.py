from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..agent.executor import start_execution, start_retry
from ..database import get_db
from ..events import subscribe, unsubscribe
from ..models import Execution, Step, StepResult, Workflow
from ..schemas import ExecuteRequest, ExecutionOut

router = APIRouter(prefix="/api", tags=["executions"])


@router.post("/workflows/{workflow_id}/execute", response_model=ExecutionOut)
def execute_workflow(workflow_id: str, payload: ExecuteRequest, db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    if not workflow.steps:
        raise HTTPException(status_code=400, detail="Workflow must contain at least one step")
    execution = Execution(workflow_id=workflow_id, status="pending", input=payload.input)
    db.add(execution)
    db.commit()
    db.refresh(execution)
    for step in workflow.steps:
        db.add(StepResult(execution_id=execution.id, step_id=step.id, status="pending"))
    db.commit()
    db.refresh(execution)
    start_execution(execution.id)
    return execution


@router.get("/executions/{execution_id}", response_model=ExecutionOut)
def get_execution(execution_id: str, db: Session = Depends(get_db)):
    execution = db.get(Execution, execution_id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return execution


@router.get("/executions/{execution_id}/stream")
def stream_execution(execution_id: str, db: Session = Depends(get_db)):
    execution = db.get(Execution, execution_id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    queue = subscribe(execution_id)

    def event_stream():
        try:
            yield f"event: execution_update\ndata: {{\"execution_id\": \"{execution_id}\", \"status\": \"{execution.status}\"}}\n\n"
            if execution.status in {"completed", "failed"}:
                return
            while True:
                payload = queue.get()
                yield payload
                if "event: execution_update" in payload and ('"status": "completed"' in payload or '"status": "failed"' in payload):
                    return
        finally:
            unsubscribe(execution_id, queue)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/executions/{execution_id}/steps/{step_id}/retry", response_model=ExecutionOut)
def retry_execution_step(execution_id: str, step_id: str, db: Session = Depends(get_db)):
    execution = db.get(Execution, execution_id)
    step = db.get(Step, step_id)
    if execution is None or step is None:
        raise HTTPException(status_code=404, detail="Execution or step not found")
    result = db.query(StepResult).filter_by(execution_id=execution_id, step_id=step_id).one_or_none()
    if result is None:
        raise HTTPException(status_code=404, detail="Step result not found")
    start_retry(execution_id, step_id)
    db.refresh(execution)
    return execution
