from typing import List, Literal, Optional

import logging

from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage

from ..state import AgentState, Issue
from ..llm import get_llm
from ..tools import linter_tool

logger = logging.getLogger(__name__)


class EvaluatorDecision(BaseModel):
    status: Literal["PASSED", "FAILED"] = Field(
        description="PASSED if there are no issues; FAILED if code needs correction."
    )
    issues: List[Issue] = Field(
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
    logger.info(f"Agent_Invoked,'evaluator_node',''")

    code_content = state.get("workspace", {}).get("main.py", "")
    linter_result = linter_tool.invoke({"file_path": "main.py", "code": code_content})

    # Build context for the LLM
    user_prompt = (
        f"=== Linter Output ===\n{linter_result}\n\n"
        f"=== Source Code (main.py) ===\n{code_content}\n"
        f"=== End ===\n\nReturn your decision as structured output."
    )

    llm = get_llm().with_structured_output(EvaluatorDecision)
    decision: EvaluatorDecision = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ])

    if decision.status == "FAILED" and decision.issues:
        logger.info(f"Agent_Resolved,'evaluator_node','{len(decision.issues)} issue(s) found'")
        return {
            "evaluation_passed": False,
            "issues": decision.issues,
        }

    logger.info(f"Agent_Resolved,'evaluator_node','PASSED'")
    return {
        "evaluation_passed": True,
        "issues": [],
    }