#!/usr/bin/env python3
"""LangGraph application that generates, runs, and evaluates Python code based on user description."""

import argparse
import logging
import os
import threading
import time
import traceback
import uuid

from dotenv import load_dotenv
from utils.graph import generate_graph
from utils.llm import get_llm
from utils.logging import add_file_handler, set_global_agent_id, setup_global_logging
from utils.state import AgentState
from utils.tools import update_project_folder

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
    parse_args()

    # Set up global logging with agent_id on the root logger
    # so all modules (user_nodes, graph, state, etc.) inherit it.
    setup_global_logging()

    prompts = (
        "Write a python package that includes a function to calculate the distance between two geographic coordinates using the Haversine formula.",
        "Write a python package for working with coordinates composed of latitude and longitude values.  It should include a function to calculate the distance between two geographic coordinates using the Haversine formula.  And a function to calculate the heading from one coordinate to another.",
        "Make a simple Python script that calculates the distance between two geographic coordinates.",
        "Build a python command-line tool for calculating geographic distances."
    )
    temperatures = [
        .1, .1, .2, .2, .3, .4, .5, .9
    ]
    p = 0
    t = 0
    initial_state = None



    while p < len(prompts) and t < len(temperatures):
        print(f"\n\n--- Running prompt {p+1}/{len(prompts)} with temperature {temperatures[t]} ---\n")
        if initial_state is None:
            # Generate or use provided unique ID
            agent_id = str(uuid.uuid4())[:8]
            set_global_agent_id(agent_id)

            # Set the project folder
            project_folder = f"tmp/{agent_id}"
            os.makedirs(project_folder, exist_ok=True)

            # Add file handler with the same AgentFormatter
            add_file_handler(f"{project_folder}/workflow.log")

            # Update project folder for tools and file operations
            update_project_folder(project_folder)

            # Initialize the LLM with the specified model and temperature
            get_llm(temperature=temperatures[t])

            # Build the initial state for the agent
            initial_state = AgentState()
            initial_state["user_request"] = prompts[p]
            initial_state["project_folder"] = project_folder


            # Generate the state graph for the agent
            graph = generate_graph()

            LOG_PATH = f"{project_folder}/workflow.log"
            TIMEOUT_SECONDS = 300  # 5 minutes

            # --- run graph.invoke in a worker thread so we can interrupt it ---
            invoke_result = [None]
            invoke_exc    = [None]
            invoke_done   = threading.Event()

            def _invoke_worker():
                try:
                    invoke_result[0] = graph.invoke(initial_state)
                except Exception as e:
                    invoke_exc[0] = e

            worker_thread = threading.Thread(target=_invoke_worker, daemon=True)
            worker_thread.start()

            # --- monitor workflow.log for idle time ---
            def _monitor_idle():
                """Periodically check the log mtime; set idle_timeout when it goes quiet."""
                while True:
                    if os.path.exists(LOG_PATH):
                        try:
                            last_mod = os.path.getmtime(LOG_PATH)
                        except OSError:
                            last_mod = 0
                        if time.time() - last_mod > TIMEOUT_SECONDS:
                            idle_timeout.set()
                            return
                    # Poll every 30 seconds; stops when invoke_done fires.
                    if invoke_done.wait(timeout=30):
                        return

            idle_timeout = threading.Event()
            monitor_thread = threading.Thread(target=_monitor_idle, daemon=True)
            monitor_thread.start()

            logger.info("Workflow,'START',''")

        try:
            # Wait for the worker to finish, waking every 30 s to check idle timeout.
            while not invoke_done.wait(timeout=30):
                if idle_timeout.is_set():
                    break

            if idle_timeout.is_set():
                logger.warning(f"Log '{LOG_PATH}' idle >{TIMEOUT_SECONDS}s; skipping remaining workflow work.")
                result = None
                
                # Advance prompt/temperature indices.
                t += 1
                if t >= len(temperatures):
                    t = 0  # Reset temperature index if it exceeds the list length
                    p += 1
                initial_state = None  # Reset state for next iteration
            else:
                # Worker finished — collect its result/exception.
                worker_thread.join(timeout=5)
                if invoke_exc[0]:
                    raise invoke_exc[0]
                result = invoke_result[0]
                logger.info(f"Workflow,'END','{result}'")
                
                # Advance prompt/temperature indices.
                t += 1
                if t >= len(temperatures):
                    t = 0  # Reset temperature index if it exceeds the list length
                    p += 1
                initial_state = None  # Reset state for next iteration
        except Exception as e:
            logger.error(f"Workflow,'ERROR','{e}'")
            traceback.print_exc()
            logger.error(f"State at error: {initial_state}")

            if hasattr(e, 'completion') and e.completion is not None:
                print("Token usage:", e.completion.usage)
                print("Partial content:", e.completion.choices[0].message.content)
                
            # Advance prompt/temperature indices.
            t += 1
            if t >= len(temperatures):
                t = 0  # Reset temperature index if it exceeds the list length
                p += 1
            initial_state = None  # Reset state for next iteration

        invoke_done.set()  # signal monitor to stop polling.



if __name__ == "__main__":
    main()