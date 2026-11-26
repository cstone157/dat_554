import operator
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class Task(BaseModel):
    id: str = Field(description="Unique task identifier, e.g., TASK-01")
    title: str
    description: str
    dependencies: list[str] = Field(default_factory=list)
    status: Literal["pending", "in_progress", "evaluated", "coded", "completed", "failed"] = "pending"
    assigned_files: list[str] = Field(default_factory=list)


class Issue(BaseModel):
    source_agent: Literal[
        "Evaluator", "Final_Test", "Router", "Executor", "Code"
    ]
    severity: Literal["low", "medium", "high", "critical"]
    description: str
    task_id: str | None = None
    suggested_fix: str | None = None


class ExecutionResult(BaseModel):
    task_id: str
    stdout: str
    stderr: str
    return_code: int
    duration_seconds: float
    docker_container: str


class AgentState(TypedDict):
    # ── Core Inputs ──────────────────────────────────────────────
    project_folder: str                        # Root folder of the project
    user_request: str                          # Raw user description
    project_specification: str | None       # Structured plan from Plan agent

    # ── Task Tracking ────────────────────────────────────────────
    tasks: list[Task]                          # Decomposed task list
    current_task_id: str | None             # Currently processing task
    completed_tasks: list[str]                 # Finished task IDs

    # ── Code & Execution ─────────────────────────────────────────
    workspace: dict[str, str]                  # File path → content  # Consider deleting me
    execution_results: Annotated[
        list[ExecutionResult], operator.add   # Accumulated results
    ]

    # ── Evaluation ───────────────────────────────────────────────
    issues: Annotated[list[Issue], operator.add]  # Accumulated issues
    evaluation_passed: bool                    # Latest evaluator result
    final_test_passed: bool                    # Final test result

    # ── Orchestration Control ────────────────────────────────────
    workflow_phase: str                        # Current phase identifier
    iteration_count: int                       # Loop counter
    orchestration_log: list[str]               # Log of orchestration decisions
    max_iterations: int                        # Safety limit (default 250)
    eval_periodicity: int                      # Run evaluator every N iterations (default 3)
    next_node: str                             # Next routing target
    max_retries: int                            # Max retries for code generation (default 5)