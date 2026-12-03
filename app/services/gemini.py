import logging
from typing import Generator, List, Dict, Any
from google import genai
from google.genai import types
from google.genai.errors import APIError
from app.config import settings

logger = logging.getLogger("geminihub.gemini")

class GeminiServiceError(Exception):
    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)

class GeminiService:
    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY.strip()
        self._client = None

    @property
    def is_configured(self) -> bool:
        key = self.api_key.strip()
        return bool(key and key.lower() not in {
            "your_google_ai_studio_api_key_here",
            "your_gemini_api_key_here",
        })

    @property
    def client(self) -> genai.Client:
        if not self.is_configured:
            raise GeminiServiceError(
                "GEMINI_API_KEY is not configured. Add your free Google AI Studio key to .env.",
                status_code=401,
            )
        if self._client is None:
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(api_version="v1beta"),
            )
        return self._client

    def _handle_api_error(self, err: APIError) -> GeminiServiceError:
        code = getattr(err, "code", 500) or 500
        msg = str(err)
        if code == 400:
            return GeminiServiceError(f"Invalid request or unsupported model parameters: {msg}", 400)
        if code in (401, 403):
            return GeminiServiceError("Authentication failed. Check that your GEMINI_API_KEY is valid.", 401)
        if code == 404:
            return GeminiServiceError("Selected Gemini model was not found or is unavailable on your API key.", 404)
        if code == 429:
            return GeminiServiceError(
                "Gemini Free Tier rate limit or quota exceeded. Wait briefly or select gemini-3.5-flash-lite.",
                429,
            )
        return GeminiServiceError(f"Gemini API error ({code}): {msg}", 502)

    def list_available_models(self) -> List[Dict[str, Any]]:
        try:
            models = []
            for m in self.client.models.list():
                actions = getattr(m, "supported_actions", []) or []
                if "generateContent" in actions:
                    name = m.name.replace("models/", "") if m.name else ""
                    models.append({
                        "id": name,
                        "display_name": getattr(m, "display_name", name),
                        "description": getattr(m, "description", ""),
                        "input_token_limit": getattr(m, "input_token_limit", None),
                        "output_token_limit": getattr(m, "output_token_limit", None),
                    })
            return models
        except GeminiServiceError:
            raise
        except APIError as e:
            raise self._handle_api_error(e)
        except Exception as e:
            logger.exception("Failed to list Gemini models")
            raise GeminiServiceError(f"Network or SDK error fetching models: {str(e)}", 503)

    def generate_text(
        self,
        prompt: str,
        model: str,
        system_instruction: str | None = None,
        history: List[Dict[str, str]] | None = None,
    ) -> str:
        try:
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
            )
            contents = []
            if history:
                for msg in history:
                    contents.append(
                        types.Content(
                            role=msg["role"],
                            parts=[types.Part.from_text(text=msg["content"])],
                        )
                    )
            contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=prompt)],
                )
            )

            response = self.client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            return response.text or ""
        except GeminiServiceError:
            raise
        except APIError as e:
            raise self._handle_api_error(e)
        except Exception as e:
            logger.exception("Gemini generation failed")
            raise GeminiServiceError(f"Failed to communicate with Gemini API: {str(e)}", 503)

    def stream_text(
        self,
        prompt: str,
        model: str,
        system_instruction: str | None = None,
        history: List[Dict[str, str]] | None = None,
    ) -> Generator[str, None, None]:
        try:
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
            )
            contents = []
            if history:
                for msg in history:
                    contents.append(
                        types.Content(
                            role=msg["role"],
                            parts=[types.Part.from_text(text=msg["content"])],
                        )
                    )
            contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=prompt)],
                )
            )

            response_stream = self.client.models.generate_content_stream(
                model=model,
                contents=contents,
                config=config,
            )
            for chunk in response_stream:
                if chunk.text:
                    yield chunk.text
        except GeminiServiceError:
            raise
        except APIError as e:
            raise self._handle_api_error(e)
        except Exception as e:
            logger.exception("Gemini streaming failed")
            raise GeminiServiceError(f"Streaming error: {str(e)}", 503)

gemini_service = GeminiService()
