from abc import ABC, abstractmethod
from typing import Type, TypeVar, Optional
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

class LLMAdapter(ABC):
    @abstractmethod
    def extract(self, prompt: str, schema: Type[T], retry_feedback: Optional[str] = None) -> T:
        """
        Extract structured data using the prompt and validate against the schema.
        """
        pass
