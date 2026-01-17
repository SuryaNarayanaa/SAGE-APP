"""
OpenRouter LLM client wrapper.
Provides async interface for OpenRouter API inference with support for multiple models.
"""

import asyncio
from typing import Optional, AsyncIterator
import logging

import httpx

from ..config.settings import settings


logger = logging.getLogger(__name__)


# Popular OpenRouter models with their identifiers
OPENROUTER_MODELS = {
    # Free models
    "nvidia/nemotron-3-nano-30b-a3b:free": "Nvidia Nemotron 3 Nano (Free)",
    "deepseek/deepseek-r1-0528:free": "DeepSeek R1 (Free)",
    "google/gemma-3-1b-it:free": "Gemma 3 1B (Free)",
    "meta-llama/llama-3.2-3b-instruct:free": "Llama 3.2 3B (Free)",
    "qwen/qwen3-4b:free": "Qwen 3 4B (Free)",
    # Paid models (popular)
    "anthropic/claude-sonnet-4": "Claude Sonnet 4",
    "anthropic/claude-3.5-sonnet": "Claude 3.5 Sonnet",
    "openai/gpt-4o": "GPT-4o",
    "openai/gpt-4o-mini": "GPT-4o Mini",
    "google/gemini-2.0-flash-001": "Gemini 2.0 Flash",
    "deepseek/deepseek-chat-v3-0324": "DeepSeek Chat V3",
    "meta-llama/llama-3.3-70b-instruct": "Llama 3.3 70B",
}


class OpenRouterClient:
    """
    Async wrapper for OpenRouter API inference.
    Supports multiple models through OpenRouter's unified API.
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(
        self,
        api_key: str = None,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        site_url: str = "https://sage-ai.local",
        site_name: str = "SAGE AI",
    ):
        """
        Initialize OpenRouter client.

        Args:
            api_key: OpenRouter API key
            model: Model identifier (e.g., "deepseek/deepseek-r1-0528:free")
            temperature: Sampling temperature
            max_tokens: Maximum output tokens
            site_url: Your site URL for OpenRouter attribution
            site_name: Your site name for OpenRouter attribution
        """
        self.api_key = api_key or settings.openrouter_api_key
        self.model = model or settings.openrouter_model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.site_url = site_url
        self.site_name = site_name
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "HTTP-Referer": self.site_url,
                    "X-Title": self.site_name,
                    "Content-Type": "application/json",
                },
                timeout=120.0,
            )
        return self._client

    async def close(self):
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None,
        model: str = None,
    ) -> str:
        """
        Generate text from prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override temperature
            max_tokens: Override max tokens
            model: Override model

        Returns:
            Generated text content
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": model or self.model,
                    "messages": messages,
                    "temperature": temperature or self.temperature,
                    "max_tokens": max_tokens or self.max_tokens,
                },
            )
            response.raise_for_status()
            data = response.json()

            if "choices" in data and len(data["choices"]) > 0:
                return data["choices"][0]["message"]["content"]
            else:
                raise ValueError(f"Unexpected response format: {data}")

        except httpx.HTTPStatusError as e:
            logger.error(f"OpenRouter API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"OpenRouter generation failed: {e}")
            raise

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = None,
        model: str = None,
    ) -> AsyncIterator[str]:
        """
        Generate text with streaming output.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override temperature
            model: Override model

        Yields:
            Text chunks as they are generated
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            async with self.client.stream(
                "POST",
                "/chat/completions",
                json={
                    "model": model or self.model,
                    "messages": messages,
                    "temperature": temperature or self.temperature,
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            import json

                            data = json.loads(data_str)
                            if "choices" in data and len(data["choices"]) > 0:
                                delta = data["choices"][0].get("delta", {})
                                if "content" in delta:
                                    yield delta["content"]
                        except json.JSONDecodeError:
                            continue

        except Exception as e:
            logger.error(f"OpenRouter streaming failed: {e}")
            raise

    async def chat(
        self,
        messages: list[dict],
        temperature: float = None,
        model: str = None,
    ) -> str:
        """
        Multi-turn chat with message history.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Override temperature
            model: Override model

        Returns:
            Generated reply content
        """
        # Convert to OpenRouter format (already compatible with OpenAI format)
        formatted_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            # OpenRouter uses "assistant" not "model"
            if role == "model":
                role = "assistant"
            formatted_messages.append({"role": role, "content": content})

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": model or self.model,
                    "messages": formatted_messages,
                    "temperature": temperature or self.temperature,
                },
            )
            response.raise_for_status()
            data = response.json()

            if "choices" in data and len(data["choices"]) > 0:
                return data["choices"][0]["message"]["content"]
            else:
                raise ValueError(f"Unexpected response format: {data}")

        except Exception as e:
            logger.error(f"OpenRouter chat failed: {e}")
            raise

    async def is_available(self) -> bool:
        """Check if OpenRouter API is available and key is valid."""
        if not self.api_key:
            return False
        try:
            # Check key validity by fetching models
            response = await self.client.get("/models")
            return response.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[dict]:
        """List available models from OpenRouter."""
        try:
            response = await self.client.get("/models")
            response.raise_for_status()
            data = response.json()
            return data.get("data", [])
        except Exception as e:
            logger.error(f"Failed to list OpenRouter models: {e}")
            return []

    @staticmethod
    def get_popular_models() -> dict[str, str]:
        """Get dict of popular model IDs to display names."""
        return OPENROUTER_MODELS.copy()


# Default instance (uses settings)
openrouter_client = OpenRouterClient()
