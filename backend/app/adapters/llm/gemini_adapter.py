import json
import httpx
from typing import Type, TypeVar, Optional
from pydantic import BaseModel
from backend.app.adapters.llm.base import LLMAdapter

T = TypeVar("T", bound=BaseModel)

def clean_json_text(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text

class GeminiAdapter(LLMAdapter):
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        self.api_key = api_key
        self.model = model
        self.url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    def extract(self, prompt: str, schema: Type[T], retry_feedback: Optional[str] = None) -> T:
        if retry_feedback:
            full_prompt = f"{prompt}\n\n[RETRY FEEDBACK]:\n{retry_feedback}\n\nPlease fix the extraction based on the feedback above."
        else:
            full_prompt = prompt

        payload = {
            "contents": [{
                "parts": [{"text": full_prompt}]
            }],
            "generationConfig": {
                "responseMimeType": "application/json"
            }
        }
        
        headers = {"Content-Type": "application/json"}
        
        response = httpx.post(self.url, json=payload, headers=headers, timeout=30.0)
        response.raise_for_status()
        
        res_data = response.json()
        
        try:
            text = res_data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as e:
            raise ValueError(f"Malformed Gemini API response format: {res_data}") from e
            
        cleaned_text = clean_json_text(text)
        try:
            data = json.loads(cleaned_text)
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse LLM response as JSON: {cleaned_text}") from e
            
        return schema.model_validate(data)
