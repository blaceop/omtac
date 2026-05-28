import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Step, Workflow
from ..schemas import ReorderSteps, StepCreate, StepOut, StepUpdate, WorkflowCreate, WorkflowOut, WorkflowUpdate

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


def parse_step(step: Step) -> StepOut:
    return StepOut(id=step.id, position=step.position, type=step.type, name=step.name, config=json.loads(step.config))


def workflow_out(workflow: Workflow) -> WorkflowOut:
    return WorkflowOut(id=workflow.id, name=workflow.name, steps=[parse_step(step) for step in workflow.steps])


@router.get("", response_model=list[WorkflowOut])
def list_workflows(db: Session = Depends(get_db)):
    workflows = db.query(Workflow).order_by(Workflow.updated_at.desc()).all()
    return [workflow_out(workflow) for workflow in workflows]


@router.post("", response_model=WorkflowOut)
def create_workflow(payload: WorkflowCreate, db: Session = Depends(get_db)):
    workflow = Workflow(name=payload.name)
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow_out(workflow)


@router.get("/{workflow_id}", response_model=WorkflowOut)
def get_workflow(workflow_id: str, db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow_out(workflow)


@router.put("/{workflow_id}", response_model=WorkflowOut)
def update_workflow(workflow_id: str, payload: WorkflowUpdate, db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    workflow.name = payload.name
    db.commit()
    db.refresh(workflow)
    return workflow_out(workflow)


@router.delete("/{workflow_id}")
def delete_workflow(workflow_id: str, db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    db.delete(workflow)
    db.commit()
    return {"ok": True}


@router.post("/{workflow_id}/steps", response_model=StepOut)
def create_step(workflow_id: str, payload: StepCreate, db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    max_position = max([step.position for step in workflow.steps], default=-1)
    step = Step(
        workflow_id=workflow_id,
        position=max_position + 1,
        type=payload.type,
        name=payload.name,
        config=json.dumps(payload.config),
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    return parse_step(step)


@router.put("/{workflow_id}/steps/{step_id}", response_model=StepOut)
def update_step(workflow_id: str, step_id: str, payload: StepUpdate, db: Session = Depends(get_db)):
    step = db.get(Step, step_id)
    if step is None or step.workflow_id != workflow_id:
        raise HTTPException(status_code=404, detail="Step not found")
    if payload.type is not None:
        step.type = payload.type
    if payload.name is not None:
        step.name = payload.name
    if payload.config is not None:
        step.config = json.dumps(payload.config)
    if payload.position is not None:
        step.position = payload.position
    db.commit()
    db.refresh(step)
    return parse_step(step)


@router.delete("/{workflow_id}/steps/{step_id}")
def delete_step(workflow_id: str, step_id: str, db: Session = Depends(get_db)):
    step = db.get(Step, step_id)
    if step is None or step.workflow_id != workflow_id:
        raise HTTPException(status_code=404, detail="Step not found")
    db.delete(step)
    db.commit()
    steps = db.query(Step).filter(Step.workflow_id == workflow_id).order_by(Step.position).all()
    for index, remaining in enumerate(steps):
        remaining.position = index
    db.commit()
    return {"ok": True}


@router.post("/{workflow_id}/steps/reorder", response_model=WorkflowOut)
def reorder_steps(workflow_id: str, payload: ReorderSteps, db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    steps = {step.id: step for step in workflow.steps}
    if set(steps.keys()) != set(payload.order):
        raise HTTPException(status_code=400, detail="Order must contain every step exactly once")
    for position, step_id in enumerate(payload.order):
        steps[step_id].position = position
    db.commit()
    db.refresh(workflow)
    return workflow_out(workflow)
