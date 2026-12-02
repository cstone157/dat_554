#!/usr/bin/env python3
"""LangGraph application that generates, runs, and evaluates Python code based on user description."""

import argparse
import logging
import json
import os
import shutil
import traceback
import uuid

from dotenv import load_dotenv
from utils.graph import generate_graph
from utils.llm import get_llm
from utils.logging import add_file_handler, set_global_agent_id, setup_global_logging, remove_file_handler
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
        "Build a python command-line tool for calculating geographic distances.",
        "Create a command-line interface for calculating geographic distances, the command should allow users to specify the coordinates and select the operation to perform."
    )
    temperatures = [
        0.01, 0.05, 0.10, 0.15, 0.20, 0.25, 
    ]
    p = 0
    t = 0
    initial_state = None



    while p < len(prompts) and t < len(temperatures):
        print(f"\n\n--- Running prompt {p+1}/{len(prompts)} with temperature {temperatures[t]} ---\n")
        # Generate or use provided unique ID
        agent_id = str(uuid.uuid4())[:8]
        set_global_agent_id(agent_id)

        # Set the project folder
        project_folder = f"/home/cstone/source/ang_projects/{agent_id}"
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
        try:
            logger.info(f"Workflow,'START','Prompt: {prompts[p]}', 'Temperature: {temperatures[t]}'")
            result = graph.invoke(initial_state)
            logger.info(f"Workflow,'END',''")

            with open(f"{project_folder}/final_state.json", "w") as f:
                str_result = "{"
                for key, value in result.items():
                    if isinstance(value, str):
                        str_result += f'"{key}": "{value}", '
                    elif isinstance(value, list):
                        if len(value) > 0:
                            str_result += f'"{key}": '
                            if value[0].__class__.__name__ == "Task":
                                str_result += "["
                                for task in value:
                                    str_result += f'{{"id": "{task.id}", "description": "{task.description}"}}, '
                                str_result = str_result.rstrip(", ") + "], "
                            elif value[0].__class__.__name__ == "Issue":
                                str_result += "["
                                for issue in value:
                                    str_result += f'{{"source_agent": "{issue.source_agent}", "severity": "{issue.severity}", "description": "{issue.description}"}}, '
                                str_result = str_result.rstrip(", ") + "], "
                            else:
                                str_result += f"{value}, "
                        else:
                            str_result += f'"{key}": [], '
                    else:
                        str_result += f'"{key}": "{value}", '
                str_result = str_result.rstrip(", ") + "}"
                f.write(str_result)

                # f.write(result.json(indent=4))
                # f.write(result.model_dump(mode="json"), indent=4)
                # json.dump(result, f, indent=4)
        except Exception as e:
            logger.error(f"Workflow,'ERROR','{e}'")
            traceback.print_exc()

            with open(f"{project_folder}/final_state.json", "w") as f:
                json.dump(initial_state, f, indent=4)
            with open(f"{project_folder}/error.log", "w") as f:
                f.write(traceback.format_exc())
                
            if hasattr(e, 'completion') and e.completion is not None:
                print("Token usage:", e.completion.usage)
                print("Partial content:", e.completion.choices[0].message.content)

        remove_file_handler(f"{project_folder}/workflow.log")  # Clean up the file handler after each run
        new_location = shutil.move(project_folder, f"/home/cstone/source/ang_projects_exported/{agent_id}")
        print(f"Project folder moved to: {new_location}")

        # Advance prompt/temperature indices.
        t += 1
        if t >= len(temperatures):
            t = 0  # Reset temperature index if it exceeds the list length
            p += 1
        initial_state = None  # Reset state for next iteration


if __name__ == "__main__":
    main()