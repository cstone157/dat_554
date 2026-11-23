#!/usr/bin/env python3
"""LangGraph application that generates, runs, and evaluates Python code based on user description."""

import argparse
import logging
import os
import uuid
import traceback

from dotenv import load_dotenv

from utils.tools import update_project_folder
from utils.graph import generate_graph, generate_code_test_graph
from utils.llm import get_llm, update_llm_config
from utils.logging import setup_global_logging, set_global_agent_id, add_file_handler
from utils.state import AgentState, Task

logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="LangGraph Code Generator & Evaluator")
    parser.add_argument("--model", type=str, default=None,
                        help="LLM model name (overrides LLM_MODEL_NAME env var)")
    parser.add_argument("-p", "--project_folder", required=True, type=str,
                        help="Project folder path")
    parser.add_argument("-u", "--user_request", type=str, default=None,
                        help="Initial user prompt for code generation (skips interactive input)")
    parser.add_argument("-i", "--id", type=str, default=None, dest="agent_id",
                        help="Unique identifier for this agent run (auto-generated if not provided)")
    parser.add_argument("-s", "--skip_feedback", action="store_true", default=False,
                        help="Skip asking the user for feedback during execution")
    parser.add_argument("--eval_threshold", type=float, default=None,
                        help="Minimum evaluation score (0-10) to pass review. Can also be set via EVAL_THRESHOLD env var.")
    parser.add_argument("--max_retries", type=int, default=5,
                        help="Maximum number of code regeneration attempts per task (default: 5)")
    parser.add_argument("--max_tool_calls", type=int, default=20,
                        help="Maximum number of tool calls per task (default: 20)")
    return parser.parse_args()

def main():
    """Main entry point: build and run the LangGraph workflow."""
    args = parse_args()

    # Set EVAL_THRESHOLD env var if user passed --eval_threshold
    # if args.eval_threshold is not None:
    #     os.environ["EVAL_THRESHOLD"] = str(args.eval_threshold)

    # Generate or use provided unique ID
    agent_id = args.agent_id or str(uuid.uuid4())[:8]

    # Set up global logging with agent_id on the root logger
    # so all modules (user_nodes, graph, state, etc.) inherit it.
    setup_global_logging()
    set_global_agent_id(agent_id)

    # Add file handler with the same AgentFormatter
    add_file_handler(args.project_folder + "/workflow.log")

    # Update project folder for tools and file operations
    update_project_folder(args.project_folder)

    # Initialize the LLM with the specified model and temperature
    llm = get_llm(temperature=args.model)

    # Build the initial state for the agent
    initial_state = AgentState()
    initial_state["user_request"] = args.user_request
    # initial_state["agent_id"] = agent_id
    initial_state["project_folder"] = args.project_folder
    # initial_state["skip_user_prompt"] = args.skip_feedback
    # initial_state["eval_threshold"] = args.eval_threshold
    # initial_state["max_retries"] = args.max_retries
    # initial_state["max_tool_calls"] = args.max_tool_calls

    # Generate the state graph for the agent
    graph = generate_graph()

    try:
        logger.info(f"Workflow,'START',''")
        # Run the agent with the initial state and the generated graph
        result = graph.invoke(initial_state)
        # print(result)
        logger.info(f"Workflow,'END','{result}'")
    except Exception as e:
        logger.error(f"Workflow,'ERROR','{e}'")
        traceback.print_exc()
        logger.error(f"State at error: {initial_state}")
        
        # 2. Inspect the partial response and token usage that caused the cutoff
        if e.completion:
            print("Token usage:", e.completion.usage)
            print("Partial content:", e.completion.choices[0].message.content)

    # add_file_handler("./workflow.log") # DELETE ME: For testing, write logs to current directory
    # task_msgs = [
    #     ("REPO-01", "Create standard Python project layout (`src/`, `tests/`, `docs/`, `scripts/`) and initialize version control."),
    #     ("GDC-001", "Set up Python project scaffold with `pyproject.toml`, source layout (`src/geodistance/`), test directory, and dependency management."),
    #     ("T1.2", "Verify Python 3.7+ runtime compatibility and ensure no external dependencies are required."),
    #     ("T1.1", "Create Git repository, establish directory layout (`app/`, `app/services/`, `app/templates/`, `data/`, `tests/`), and initialize `.gitignore` for Python/Docker artifacts."),
    #     ("BE-01", "Create `app.py` with Flask initialization, static/template folder configuration, and root route."),
    #     ("INIT-01", "Create Git repository, establish main/develop branches, and configure branch protection rules."),
    #     ("T-01", "Create project skeleton with standard directories (src/, tests/, configs/, docs/, proto/). Add pyproject.toml, .gitignore, and README template."),
    #     ("T-01", "Set up project structure, configure Poetry for dependency management, and establish CI/CD pipeline skeleton."),
    #     ("T1.1", "Set up Python project scaffolding with `pyproject.toml`, `src/csv_validator/`, `tests/`, and `docs/` directories."),
    #     ("T1.1", "Initialize repository, configure Python environment (uv/poetry), add linting/formatting (ruff/black), type checking (mypy), and CI pipeline skeleton."),
    #     ("T-01", "Set up project structure, linting, type checking (mypy), and CI pipeline for automated builds/tests."),
    # ]
    # state_list = []
    # i = 0
    # for t in task_msgs:
    #     state_list.append(AgentState(
    #         user_request="Create a python project to read in a CSV file and calculate the distance between two geographic coordinates.",
    #         project_folder=f"tmp/project_{i}",
    #         agent_id=str(uuid.uuid4())[:8],
    #         skip_user_prompt=False,
    #         current_task_id=t[0],
    #         tasks=[Task(id=t[0], description=t[1], title=t[1])],
    #     ))
    #     i += 1

    # graph = generate_code_test_graph()
    # for state in state_list:
    #     set_global_agent_id(state["agent_id"])
    #     update_project_folder(state["project_folder"])
    #     os.makedirs(state["project_folder"], exist_ok=True)
    #     try:
    #         logger.info(f"Workflow,'START','{state['agent_id']}'")
    #         result = graph.invoke(state)
    #         logger.info(f"Workflow,'END','{result}'")
    #     except Exception as e:
    #         logger.error(f"Workflow,'ERROR','{e}'")
    #         traceback.print_exc()
    #         if e.completion:
    #             print("Token usage:", e.completion.usage)
    #             print("Partial content:", e.completion.choices[0].message.content)


if __name__ == "__main__":
    main()