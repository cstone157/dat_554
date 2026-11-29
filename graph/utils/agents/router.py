import json
import logging
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai.chat_models.base import OpenAITimeoutError

from pydantic import BaseModel, Field

from ..llm import get_llm
from ..state import AgentState

logger = logging.getLogger(__name__)

class RouterDecision(BaseModel):
    next_node: Literal["Planner", "Tasker", "Coder", "Evaluator", "Final_Test", "COMPLETE"] = Field(
        description="The target worker to route to next."
    )
    reasoning: str = Field(description="System diagnostic reasoning for this routing decision.")
    current_task_id: str | None = Field(None, description="Selects or updates the current task ID to execute.")

ROUTER_SYSTEM_PROMPT = """You are the Lead Systems Architect and Routing Supervisor for an automated software engineering platform.
Evaluate the current system state and route control cleanly:
1. If no architectural plan exists -> Route to 'Planner'.
2. If a plan exists but no tasks are decomposed -> Route to 'Tasker'.
3. If tasks exist, identify the first 'pending' or 'failed' task -> Route to 'Coder' and specify `current_task_id`.
4. If 3 or more tasks that generated code have not yet been evaluated -> Route to 'Evaluator'.
5. If code was recently committed -> Route to 'Evaluator'.
6. If Evaluator logged critical issues -> Route back to 'Coder'.
7. If all tasks are completed and Evaluator passed -> Route to 'Final_Test'.
8. If Final_Test passes cleanly -> Route to 'COMPLETE'.
9. If iterations exceed threshold -> Force 'COMPLETE' with appropriate issue logging.
"""

def router_node(state: AgentState):
    logger.info("Agent_Invoked,'router_node',''")

    # print(state)

    llm = get_llm().with_structured_output(RouterDecision)

    # Delete ME: For debugging, print the current state tasks and issues
    # print("Current state tasks:", [t.dict() for t in state.get("tasks", [])])
    # print("Current state issues:", [i.dict() for i in state.get("issues", [])])
    
    # State projection for token management
    summary = {
        "has_specification": state.get("project_specification") is not None,
        "task_count": len(state.get("tasks", [])),
        "tasks_status": [{"id": t.id, "status": t.status} for t in state.get("tasks", [])],
        "eval_passed": state.get("evaluation_passed", False),
        "test_passed": state.get("final_test_passed", False),
        "unresolved_issues": [i.dict() for i in state.get("issues", []) if i.severity == "critical"],
        "iterations": state.get("iteration_count", 0),
        "orchestration_log": state.get("orchestration_log", [])
    }

    retries = 0
    while True:
        try:
            decision: RouterDecision = llm.invoke([
                SystemMessage(content=ROUTER_SYSTEM_PROMPT),
                HumanMessage(content=f"System Snapshot:\n{json.dumps(summary, indent=2)}")
            ])
            
            logger.info(f"Agent_Resolved,'router_node','{decision.next_node} becasuse {decision.reasoning.split('\n')[0]}'")
            return {
                "next_node": decision.next_node,
                "current_task_id": decision.current_task_id or state.get("current_task_id"),
                "orchestration_log": state.get("orchestration_log", []) + [f"Iteration {state.get('iteration_count', 0)}: Routed to {decision.next_node} - {decision.reasoning.splitlines()[0]}"],
                # "current_issue_id": decision.current_issue_id or None,
                "iteration_count": state.get("iteration_count", 0) + 1
            }
        except OpenAITimeoutError:
            logger.error(f"Agent_Error,'router_node','LLM invocation timed out'")
            retries += 1
            if retries >= state.get("max_retries", 5):
                raise RuntimeError(f"LLM invocation timed out after {retries} retries.")
            logger.info(f"Agent_Retrying,'router_node','Retrying LLM invocation ({retries}/{state.get('max_retries', 5)})'")