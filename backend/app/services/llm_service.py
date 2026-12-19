import base64
import json
import logging
import re
from typing import Any, Optional, Type, TypeVar

from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _extract_json_object(raw: str) -> dict[str, Any]:
    """Safely extract the first JSON object from an LLM text response."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"data": parsed}
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else {"data": parsed}
        except json.JSONDecodeError:
            pass
    raise ValueError("LLM did not return valid JSON")


class LLMService:
    """Unified configurable LLM wrapper supporting Gemini, Groq, and OpenAI."""

    def get_active_provider(self) -> Optional[str]:
        preferred = (settings.DEFAULT_LLM_PROVIDER or "gemini").lower()
        available = settings.available_llm_providers
        if preferred in available:
            return preferred
        return available[0] if available else None

    def get_vision_provider(self) -> Optional[str]:
        if settings.GEMINI_API_KEY.strip():
            return "gemini"
        if settings.OPENAI_API_KEY.strip():
            return "openai"
        return None

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> tuple[str, str]:
        """Returns (response_text, provider_name). Raises RuntimeError if no provider works."""
        order = []
        primary = self.get_active_provider()
        if primary:
            order.append(primary)
        for p in settings.available_llm_providers:
            if p not in order:
                order.append(p)

        if not order:
            raise RuntimeError("No LLM API key configured (set GEMINI_API_KEY, GROQ_API_KEY, or OPENAI_API_KEY).")

        last_err: Optional[Exception] = None
        for provider in order:
            try:
                if provider == "gemini":
                    return self._call_gemini_text(system_prompt, user_prompt, temperature, json_mode), "gemini"
                if provider == "groq":
                    return self._call_groq_text(system_prompt, user_prompt, temperature, json_mode), "groq"
                if provider == "openai":
                    return self._call_openai_text(system_prompt, user_prompt, temperature, json_mode), "openai"
            except Exception as exc:
                logger.warning("LLM provider '%s' failed: %s", provider, exc)
                last_err = exc

        raise RuntimeError(f"All configured LLM providers failed: {last_err}")

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Type[T],
        temperature: float = 0.1,
    ) -> tuple[T, str]:
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        enriched_system = (
            f"{system_prompt}\n\n"
            f"Respond ONLY with a single valid JSON object matching this JSON Schema:\n{schema_json}"
        )
        raw, provider = self.generate_text(
            enriched_system,
            user_prompt,
            temperature=temperature,
            json_mode=True,
        )
        data = _extract_json_object(raw)
        return schema.model_validate(data), provider

    def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
    ) -> tuple[str, str]:
        """Run multimodal vision model on a screenshot image. Returns (extracted_text, provider)."""
        provider = self.get_vision_provider()
        if not provider:
            raise RuntimeError("No multimodal vision API key configured (set GEMINI_API_KEY or OPENAI_API_KEY).")

        if provider == "gemini":
            return self._call_gemini_vision(image_bytes, mime_type, prompt), "gemini-vision"
        return self._call_openai_vision(image_bytes, mime_type, prompt), "openai-vision"

    def _call_gemini_text(self, system_prompt: str, user_prompt: str, temperature: float, json_mode: bool) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        cfg = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            response_mime_type="application/json" if json_mode else "text/plain",
        )
        resp = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=user_prompt,
            config=cfg,
        )
        return (resp.text or "").strip()

    def _call_gemini_vision(self, image_bytes: bytes, mime_type: str, prompt: str) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/png")
        resp = client.models.generate_content(
            model=settings.GEMINI_VISION_MODEL,
            contents=[prompt, part],
        )
        return (resp.text or "").strip()

    def _call_groq_text(self, system_prompt: str, user_prompt: str, temperature: float, json_mode: bool) -> str:
        from groq import Groq

        client = Groq(api_key=settings.GROQ_API_KEY)
        kwargs: dict[str, Any] = {
            "model": settings.GROQ_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = client.chat.completions.create(**kwargs)
        return (resp.choices[0].message.content or "").strip()

    def _call_openai_text(self, system_prompt: str, user_prompt: str, temperature: float, json_mode: bool) -> str:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        kwargs: dict[str, Any] = {
            "model": settings.OPENAI_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = client.chat.completions.create(**kwargs)
        return (resp.choices[0].message.content or "").strip()

    def _call_openai_vision(self, image_bytes: bytes, mime_type: str, prompt: str) -> str:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                    ],
                }
            ],
            temperature=0.1,
        )
        return (resp.choices[0].message.content or "").strip()


llm_service = LLMService()
