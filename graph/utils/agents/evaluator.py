import logging
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai.chat_models.base import OpenAITimeoutError
from pydantic import BaseModel, Field

from ..llm import get_llm
from ..state import AgentState, Issue
from ..tools import linter_tool

logger = logging.getLogger(__name__)


class EvaluatorDecision(BaseModel):
    status: Literal["PASSED", "FAILED"] = Field(
        description="PASSED if there are no issues; FAILED if code needs correction."
    )
    issues: list[Issue] = Field(
        default_factory=list,
        description="Collection of issues found in the code. Empty when status is PASSED."
    )


SYSTEM_PROMPT = """You are a Code Quality Evaluator. Your job is to review linter output and source code, then decide whether the code passes quality checks.

Rules:
- Return "PASSED" if the code has no issues that need fixing.
- Return "FAILED" with a list of Issue objects describing every problem the developer must fix.
- Each Issue must include: source_agent (always "Evaluator"), severity ("low", "medium", "high", or "critical"), description, and task_id when available.
- Be precise — do not invent issues that are not present in the linter output."""


def evaluator_node(state: AgentState):
    logger.info("Agent_Invoked,'evaluator_node',''")

    code_content = state.get("workspace", {}).get("main.py", "")
    linter_result = linter_tool.invoke({"file_path": "main.py", "code": code_content})

    # Build context for the LLM
    user_prompt = (
        f"=== Linter Output ===\n{linter_result}\n\n"
        f"=== Source Code (main.py) ===\n{code_content}\n"
        f"=== End ===\n\nReturn your decision as structured output."
    )

    llm = get_llm().with_structured_output(EvaluatorDecision)
    retries = 0
    while True:
        try:
            decision: EvaluatorDecision = llm.invoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ])

            if decision.status == "FAILED":
                logger.info(f"Agent_Resolved,'evaluator_node','{len(decision.issues)} issue(s) found'")

                # Append new issues to existing issues in the state
                existing_issues = list(state.get("issues", []) or [])
                existing_issues.extend(decision.issues)

                # Review the tasks and associate issues with their respective task IDs if possible
                for issue in existing_issues:
                    if not issue.task_id:
                        # Attempt to associate the issue with a task based on description or other heuristics
                        for task in state.get("tasks", []):
                            if task.title in issue.description or task.id in issue.description:
                                issue.task_id = task.id
                                break

                # Review the tasks and update their status based on the issues found
                for task in state.get("tasks", []):
                    task_issues = [issue for issue in existing_issues if issue.task_id == task.id]
                    if task_issues:
                        task.status = "failed"
                    else:
                        task.status = "completed"

                # Return the updated state with issues and evaluation result
                return {
                    "evaluation_passed": False,
                    "issues": existing_issues,
                }

            # If no issues were found, return a successful evaluation result
            logger.info("Agent_Resolved,'evaluator_node','PASSED'")
            return {
                "evaluation_passed": True,
                "issues": [],
            }
        except OpenAITimeoutError as e:
            logger.error(f"Agent_Error,'evaluator_node','LLM invocation timed out'")
            retries += 1
            if retries >= state.get("max_retries", 5):
                raise RuntimeError(f"LLM invocation timed out after {retries} retries.")
            logger.info(f"Agent_Retrying,'evaluator_node','Retrying LLM invocation ({retries}/{state.get('max_retries', 5)})'")
