import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai.chat_models.base import OpenAITimeoutError

from ..llm import get_llm
from ..state import AgentState
from ..tools import save_file

logger = logging.getLogger(__name__)

SYSTEM_MESSAGE = """You are an Enterprise Architect.  Design a plan to implement the user request in detail.  
The plan should include detailed steps, considerations, and potential challenges.
The language that you should use is Python."""
PROMPT = "Define an architectural spec for: {user_request}"

def planner_node(state: AgentState):
    logger.info(f"Agent_Invoked,'planner_node','{state.get('user_request', '').split('\n')[0]}'")
    
    llm = get_llm()
    prompt = PROMPT.format(user_request=state['user_request'])
    retries = 0
    while True:
        try:
            res = llm.invoke([SystemMessage(content=SYSTEM_MESSAGE), HumanMessage(content=prompt)])

            # Save the project specification to the doc folder
            save_file('docs/Plan.md', res.content)
            
            logger.info("Agent_Resolved,'planner_node',''")
            return {
                "project_specification": res.content,
                "issues": []
            }
        except OpenAITimeoutError:
            logger.error(f"Agent_Error,'planner_node','LLM invocation timed out'")
            retries += 1
            if retries >= state.get("max_retries", 5):
                raise RuntimeError(f"LLM invocation timed out after {retries} retries.")
            logger.info(f"Agent_Retrying,'planner_node','Retrying LLM invocation ({retries}/{state.get('max_retries', 5)})'")