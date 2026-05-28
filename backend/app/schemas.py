from pydantic import BaseModel, Field


class StepBase(BaseModel):
    type: str = Field(pattern="^(research|summarize|draft|classify|generate)$")
    name: str
    config: dict


class StepCreate(StepBase):
    pass


class StepUpdate(BaseModel):
    type: str | None = Field(default=None, pattern="^(research|summarize|draft|classify|generate)$")
    name: str | None = None
    config: dict | None = None
    position: int | None = None


class StepOut(StepBase):
    id: str
    position: int

    class Config:
        from_attributes = True


class WorkflowCreate(BaseModel):
    name: str


class WorkflowUpdate(BaseModel):
    name: str


class WorkflowOut(BaseModel):
    id: str
    name: str
    steps: list[StepOut] = []

    class Config:
        from_attributes = True


class ReorderSteps(BaseModel):
    order: list[str]


class ExecuteRequest(BaseModel):
    input: str = ""


class StepResultOut(BaseModel):
    id: str
    execution_id: str
    step_id: str
    status: str
    output: str | None
    error: str | None

    class Config:
        from_attributes = True


class ExecutionOut(BaseModel):
    id: str
    workflow_id: str
    status: str
    input: str
    step_results: list[StepResultOut] = []

    class Config:
        from_attributes = True
