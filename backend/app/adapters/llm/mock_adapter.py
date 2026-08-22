from typing import Type, TypeVar, Optional, Any
from pydantic import BaseModel
from backend.app.adapters.llm.base import LLMAdapter

T = TypeVar("T", bound=BaseModel)

class MockLLMAdapter(LLMAdapter):
    def __init__(self):
        self.call_count = 0
        self.preset_response: Any = None
        self.last_prompt: Optional[str] = None
        self.last_schema: Optional[Type[BaseModel]] = None
        self.last_retry_feedback: Optional[str] = None

    def set_response(self, response: Any) -> None:
        self.preset_response = response

    def extract(self, prompt: str, schema: Type[T], retry_feedback: Optional[str] = None) -> T:
        self.call_count += 1
        self.last_prompt = prompt
        self.last_schema = schema
        self.last_retry_feedback = retry_feedback
        
        if self.preset_response is not None:
            if isinstance(self.preset_response, Exception):
                raise self.preset_response
            if isinstance(self.preset_response, schema):
                return self.preset_response
            if isinstance(self.preset_response, dict):
                return schema.model_validate(self.preset_response)
            return self.preset_response
        raise ValueError("MockLLMAdapter preset response is not set.")
