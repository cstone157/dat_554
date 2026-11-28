import logging
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# Load environment variables from .env file
load_dotenv()

# Load the logger
logger = logging.getLogger(__name__)

LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "")
LLM_MODEL_NAME = os.environ.get("LLM_MODEL_NAME", "qwen3.6")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_TEMPERATURE = os.environ.get("LLM_TEMPERATURE", 0.2)
LLM_TIMEOUT = os.environ.get("LLM_TIMEOUT", 60)  # Timeout in seconds

OPEN_AI = None

def get_llm_config():
    """
    Get the current LLM configuration from environment variables.

    Returns a dictionary containing the base URL, model name, and API key.
    """
    return {
        "base_url": LLM_BASE_URL,
        "model_name": LLM_MODEL_NAME,
        "api_key": LLM_API_KEY,
        "temperature": LLM_TEMPERATURE,
        "timeout": LLM_TIMEOUT,
    }

def update_llm_config(
        base_url=None, model_name=None, api_key=None, temperature=None, timeout=None
    ): 
    """
    Update the LLM configuration with the provided values.

    Args:
        base_url (str, optional): The base URL for the LLM API.
        model_name (str, optional): The name of the LLM model.
        api_key (str, optional): The API key for accessing the LLM service.
        temperature (float, optional): The temperature setting for the LLM.
        timeout (int, optional): The timeout setting for the LLM.
    """
    global LLM_BASE_URL, LLM_MODEL_NAME, LLM_API_KEY, LLM_TEMPERATURE, OPEN_AI, LLM_TIMEOUT
    if base_url is not None:
        LLM_BASE_URL = base_url
    if model_name is not None:
        LLM_MODEL_NAME = model_name
    if api_key is not None:
        LLM_API_KEY = api_key
    if temperature is not None:
        LLM_TEMPERATURE = temperature
    if timeout is not None:
        LLM_TIMEOUT = timeout

    OPEN_AI = ChatOpenAI(
        model=LLM_MODEL_NAME,
        temperature=LLM_TEMPERATURE,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        timeout=LLM_TIMEOUT,
    )
    return OPEN_AI

def get_llm(temperature=None):
    """
    Get an instance of the ChatOpenAI LLM with the specified temperature.

    Args:
        temperature (float, optional): The temperature setting for the LLM. Defaults to LLM_TEMPERATURE.

    Returns:
        ChatOpenAI: An instance of the ChatOpenAI LLM.
    """
    global OPEN_AI
    if temperature is not None and temperature != LLM_TEMPERATURE:
        llm_config = get_llm_config()
        llm_config["temperature"] = temperature
        return ChatOpenAI(
            model=llm_config["model_name"],
            temperature=llm_config["temperature"],
            api_key=llm_config["api_key"],
            base_url=llm_config["base_url"],
            timeout=llm_config["timeout"],
        )
    if OPEN_AI is None:
        return update_llm_config()

    return OPEN_AI
