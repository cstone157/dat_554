import logging
import os
import subprocess

from langchain_core.tools import tool

from .files import get_project_folder, validate_path_within_project_folder

logger = logging.getLogger(__name__)

ENVIRONMENT_VARIABLES = None
def get_python_environment():
    """
    Setup the Python environment for the project.

    Returns:
        A dictionary containing the environment variables and project folder path.
    """
    global ENVIRONMENT_VARIABLES
    if ENVIRONMENT_VARIABLES is None:
        project_folder = get_project_folder()
        ENVIRONMENT_VARIABLES = os.environ.copy()
        ENVIRONMENT_VARIABLES["PYTHONPATH"] = os.path.join(project_folder, "src")
        ENVIRONMENT_VARIABLES["PROJECT_FOLDER"] = project_folder
    return ENVIRONMENT_VARIABLES


@tool
def setup_git_repository() -> str:
    """Initialize a Git repository in the specified project folder."""
    local_env = get_python_environment()
    logger.info(f"Tool_Invoked,'setup_git_repository','{local_env.get('PROJECT_FOLDER', '')}'")
    result = subprocess.run(["git", "init"], capture_output=True, text=True, env=local_env)
    return result.stdout.strip()

@tool
def check_python_version(path: str) -> str:
    """Check the Python version in the specified virtual environment."""
    logger.info(f"Tool_Invoked,'check_python_version','{path}'")

    resolved = validate_path_within_project_folder(path)  # Ensure the path is within the project folder
    if isinstance(resolved, str) and resolved.startswith("Error:"):
        return resolved
    
    local_env = get_python_environment()
    result = subprocess.run(["uv", "python", "--version"], capture_output=True, text=True, env=local_env)
    return result.stdout.strip()


@tool
def setup_python_environment(path: str) -> str:
    """Setup the Python environment for the specified virtual environment."""
    logger.info(f"Tool_Invoked,'setup_python_environment','{path}'")

    resolved = validate_path_within_project_folder(path)  # Ensure the path is within the project folder
    if isinstance(resolved, str) and resolved.startswith("Error:"):
        return resolved

    local_env = get_python_environment()
    result = subprocess.run(["uv", "venv"], capture_output=True, text=True, env=local_env)
    return result.stdout.strip()

@tool
def add_python_package(package_name: str) -> str:
    """Add a package to the specified uv virtual environment."""
    logger.info(f"Tool_Invoked,'add_python_package','{package_name}'")

    local_env = get_python_environment()
    result = subprocess.run(["uv", "add", package_name], capture_output=True, text=True, env=local_env)
    return result.stdout.strip()

@tool
def run_python_script(script_path: str) -> str:
    """Run a Python script in the specified uv virtual environment."""
    logger.info(f"Tool_Invoked,'run_python_script','{script_path}'")

    local_env = get_python_environment()
    # Validate the script path stays within PROJECT_FOLDER
    resolved = validate_path_within_project_folder(script_path)
    print(f"(run_python_script) Resolved script path: {resolved}")  # Debugging line

    if isinstance(resolved, str) and resolved.startswith("Error:"):
        return resolved

    print(f"(run_python_script) Resolved script path: {resolved} (10)")  # Debugging line
    result = subprocess.run(
        ["uv", "run", resolved],
        capture_output=True, text=True, env=local_env,
        timeout=60  # Set a timeout of 60 seconds for the script execution
    )

    print(f"(run_python_script) Subprocess result: {result.stdout.strip()}")  # Debugging line
    return result.stdout.strip()
