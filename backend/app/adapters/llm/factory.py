import os
from backend.app.adapters.llm.base import LLMAdapter
from backend.app.adapters.llm.gemini_adapter import GeminiAdapter
from backend.app.adapters.llm.mock_adapter import MockLLMAdapter

_global_mock_adapter = MockLLMAdapter()

def get_llm_adapter() -> LLMAdapter:
    """
    Returns the configured LLMAdapter based on environment variables.
    If LLM_PROVIDER is "mock" or if api key is missing, returns the global mock adapter.
    """
    provider = os.environ.get("LLM_PROVIDER", "mock").lower()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    model = os.environ.get("LLM_MODEL", "gemini-2.5-flash")

    if provider == "gemini" and api_key:
        return GeminiAdapter(api_key=api_key, model=model)
    
    return _global_mock_adapter

def get_global_mock_adapter() -> MockLLMAdapter:
    return _global_mock_adapter
