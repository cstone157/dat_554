import logging
import traceback

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai.chat_models.base import OpenAITimeoutError

from ..llm import get_llm
from ..state import AgentState
from ..tools import (
    add_python_package,
    append_to_file,
    check_python_version,
    create_directory,
    create_file,
    insert_into_file,
    list_files,
    read_file,
    run_python_script,
    setup_git_repository,
    setup_python_environment,
    update_file,
)

logger = logging.getLogger(__name__)

def coder_node(state: AgentState):
    import os

    from ..tools.files import get_project_folder

    # Get the current task and its description
    current_task_id = state["current_task_id"]
    current_task = None
    for t in state["tasks"]:
        if t.id == current_task_id:
            current_task = t
            break
    current_task.status = "in_progress"
    task_desc = current_task.description if current_task else "General implementation"

    # Check for any unresolved issues across all tasks and prioritize fixing them first
    all_issues = [i for i in state.get("issues", []) if i.task_id == current_task_id or i.task_id is None]
    
    if all_issues:
        # Prioritize resolving issues before implementing the task code
        prompt_parts = ["Prioritize resolving unresolved issues.\n"]
        issue_text = "\n".join([f"- [{i.severity}] {i.description}" + (f"\n  Suggested fix: {i.suggested_fix}" if i.suggested_fix else "") for i in all_issues])
        prompt_parts.append(f"Unresolved Issues to fix:\n{issue_text}")
        prompt = "\n".join(prompt_parts) + f"\n\nThen implement task: {task_desc}."
    else:
        prompt = f"Implement task: {task_desc}.\nExisting Issues to fix:\n"

    logger.info(f"Agent_Invoked,'coder_node','{prompt.split('\n')[0]}'")

    # Initialize workspace from existing files on disk (only if it's empty)
    project_folder = get_project_folder()
    workspace = dict(state.get("workspace", {}))
    if not workspace and project_folder:
        for root, dirs, files in os.walk(project_folder):
            for fname in files:
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, project_folder)
                try:
                    with open(full_path, "r") as f:
                        workspace[rel_path] = f.read()
                except Exception:
                    pass

    # Initialize the conversation with the system message and the user prompt
    conversation = [SystemMessage(content="You are a Principal Software Engineer."), HumanMessage(content=prompt)]
    llm = get_llm().bind_tools([
        create_file, read_file, list_files, insert_into_file, append_to_file, update_file,
        check_python_version, setup_python_environment, add_python_package, 
        run_python_script, create_directory, setup_git_repository
    ])

    retries = 0
    # Invoke the LLM with the conversation
    while True:
        logger.info(f"Agent_Working,'coder_node','Calling LLM {conversation[-1].content.split('\n')[0]}'")
        try:
            response = llm.invoke(conversation)
            conversation.append(response)

            # Track file paths touched by this batch so we can sync them to workspace afterward
            touched_files: set[str] = set()

            for tool_call in response.tool_calls:
                tool_name = tool_call["name"]
                tool = {
                    "create_file": create_file,
                    "read_file": read_file,
                    "list_files": list_files,
                    "insert_into_file": insert_into_file,
                    "append_to_file": append_to_file,
                    "update_file": update_file,
                    "check_python_version": check_python_version,
                    "setup_python_environment": setup_python_environment,
                    "add_python_package": add_python_package,
                    "run_python_script": run_python_script,
                    "create_directory": create_directory,
                    "setup_git_repository": setup_git_repository
                }[tool_name]
                try:
                    try:
                        result = tool.invoke(tool_call["args"])

                        # Track assigned files and touched files on disk
                        fp = tool_call["args"].get("file_path")

                        if fp:
                            if fp not in current_task.assigned_files:
                                current_task.assigned_files.append(fp)
                            if tool_name in (
                                "create_file", "read_file", "list_files",
                                "insert_into_file", "append_to_file", "update_file"
                            ):
                                touched_files.add(fp)

                        # For create/update, the content is directly available from args
                        if tool_name == "create_file" or tool_name == "update_file":
                            workspace[fp] = tool_call["args"].get("content", "")

                        conversation.append(ToolMessage(content=str(result), tool_call_id=tool_call["id"]))
                    except Exception as e:
                        fp = None
                        logger.error(f"Tool_Invoked, 'tool_call', '{e}'")
                        conversation.append(ToolMessage(content=f"Error occurred while invoking tool: {e}", tool_call_id=tool_call["id"]))

                except Exception as e:
                    trace_str = traceback.format_exc()
                    logger.error(f"Tool_Invoked, 'tool_call', 'tool call failed: {e}\n{"\\n".join(trace_str.split('\n'))}'")
                    conversation.append(ToolMessage(content=f"Tool call failed: {e}\n{trace_str}", tool_call_id=tool_call["id"]))

            # After all tools in the batch have executed on disk, sync touched files from disk into workspace.
            # This covers reads, inserts, appends, and any files whose state changed but wasn't captured above.
            if project_folder:
                for rel_path in touched_files:
                    full_path = os.path.join(project_folder, rel_path)
                    try:
                        with open(full_path, "r") as f:
                            workspace[rel_path] = f.read()
                    except Exception:
                        pass

            logger.info("Agent_Resolved,'coder_node',''")
            current_task.status = "coded"
            return {
                "workspace": workspace,
                "evaluation_passed": False  # Reset gate for Evaluator
            }

        # If the LLM invocation times out, retry up to max_retries times before failing the task
        except OpenAITimeoutError:
            logger.error(f"Agent_Error,'coder_node','LLM invocation timed out'")
            retries += 1
            if retries >= state.get("max_retries", 5):
                current_task.status = "failed"
                raise RuntimeError(f"LLM invocation timed out after {retries} retries.")
            logger.info(f"Agent_Retrying,'coder_node','Retrying LLM invocation ({retries}/{state.get('max_retries', 5)})'")
            continue
            


