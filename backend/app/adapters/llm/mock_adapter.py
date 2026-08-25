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
        
        import os
        from pydantic import RootModel
        from backend.app.schemas.extraction_schemas import ActionCandidate, DecisionCandidate, RiskCandidate
        
        if os.environ.get("MOCK_DEMO_MODE", "").lower() == "true":
            target_cls = schema
            is_root_model = issubclass(schema, RootModel)
            if is_root_model:
                annotation = schema.model_fields['root'].annotation
                if hasattr(annotation, "__args__") and annotation.__args__:
                    target_cls = annotation.__args__[0]
                else:
                    target_cls = annotation
            
            demo_responses = []
            if target_cls is ActionCandidate:
                demo_responses = [
                    ActionCandidate(
                        description="Complete the remaining authentication API work",
                        owner="John",
                        due_date="Friday",
                        evidence_quote="The authentication API is almost finished. I'll complete the remaining work by Friday.",
                        confidence=0.97
                    ),
                    ActionCandidate(
                        description="Update the API documentation",
                        owner="John",
                        due_date="UNSPECIFIED",
                        evidence_quote="Great. John, please also update the API documentation after you finish the authentication work.",
                        confidence=0.95
                    ),
                    ActionCandidate(
                        description="Check the database migration before production deployment",
                        owner="UNSPECIFIED",
                        due_date="UNSPECIFIED",
                        evidence_quote="Someone needs to check the database migration before we deploy to production.",
                        confidence=0.94
                    ),
                    ActionCandidate(
                        description="Run integration tests before deployment",
                        owner="John",
                        due_date="UNSPECIFIED",
                        evidence_quote="I'll run the integration tests before the deployment.",
                        confidence=0.96
                    )
                ]
            elif target_cls is DecisionCandidate:
                demo_responses = [
                    DecisionCandidate(
                        description="Move the production deployment to next Monday",
                        evidence_quote="Agreed. We decided to move the production deployment to next Monday.",
                        confidence=0.98,
                        rationale="UNSPECIFIED",
                        stated_by="Sarah",
                        alternatives_discussed="UNSPECIFIED"
                    )
                ]
            elif target_cls is RiskCandidate:
                demo_responses = [
                    RiskCandidate(
                        description="Database migration could delay the production release",
                        severity="UNSPECIFIED",
                        affected_area="production release",
                        evidence_quote="There is a risk that the database migration could delay the production release.",
                        confidence=0.96
                    )
                ]
            
            if is_root_model:
                return schema(demo_responses)
            else:
                if demo_responses:
                    return demo_responses[0]
                return schema.model_validate({})
                
        raise ValueError("MockLLMAdapter preset response is not set.")
