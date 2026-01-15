"""
LLM client wrapper for Ollama.
Provides async interface for local LLM inference.
"""

import asyncio
from typing import Optional, AsyncIterator
from dataclasses import dataclass
import logging

import ollama

from ..config.settings import settings


logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Response from LLM generation."""

    content: str
    model: str
    total_duration: Optional[int] = None  # nanoseconds
    prompt_eval_count: Optional[int] = None
    eval_count: Optional[int] = None

    @property
    def tokens_per_second(self) -> Optional[float]:
        if self.total_duration and self.eval_count:
            return self.eval_count / (self.total_duration / 1e9)
        return None


class LLMClient:
    """
    Async wrapper for Ollama LLM inference.
    Supports both streaming and non-streaming generation.
    """

    def __init__(
        self,
        model: str = None,
        host: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        """
        Initialize LLM client.

        Args:
            model: Ollama model name
            host: Ollama server host
            temperature: Sampling temperature
            max_tokens: Maximum output tokens
        """
        self.model = model or settings.ollama_model
        self.host = host or settings.ollama_host
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._client = None

    @property
    def client(self):
        """Get Ollama async client."""
        if self._client is None:
            self._client = ollama.AsyncClient(host=self.host)
        return self._client

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None,
        model: str = None,
    ) -> LLMResponse:
        """
        Generate text from prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override temperature
            max_tokens: Override max tokens
            model: Override model

        Returns:
            LLMResponse with generated text
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self.client.chat(
                model=model or self.model,
                messages=messages,
                options={
                    "temperature": temperature or self.temperature,
                    "num_predict": max_tokens or self.max_tokens,
                },
            )

            return LLMResponse(
                content=response["message"]["content"],
                model=response.get("model", self.model),
                total_duration=response.get("total_duration"),
                prompt_eval_count=response.get("prompt_eval_count"),
                eval_count=response.get("eval_count"),
            )

        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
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
            stream = await self.client.chat(
                model=model or self.model,
                messages=messages,
                stream=True,
                options={"temperature": temperature or self.temperature},
            )

            async for chunk in stream:
                if chunk.get("message", {}).get("content"):
                    yield chunk["message"]["content"]

        except Exception as e:
            logger.error(f"LLM streaming failed: {e}")
            raise

    async def chat(
        self, messages: list[dict], temperature: float = None, model: str = None
    ) -> LLMResponse:
        """
        Multi-turn chat with message history.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Override temperature
            model: Override model

        Returns:
            LLMResponse with generated reply
        """
        try:
            response = await self.client.chat(
                model=model or self.model,
                messages=messages,
                options={"temperature": temperature or self.temperature},
            )

            return LLMResponse(
                content=response["message"]["content"],
                model=response.get("model", self.model),
                total_duration=response.get("total_duration"),
                prompt_eval_count=response.get("prompt_eval_count"),
                eval_count=response.get("eval_count"),
            )

        except Exception as e:
            logger.error(f"LLM chat failed: {e}")
            raise

    async def is_available(self) -> bool:
        """Check if Ollama server is available."""
        try:
            await self.client.list()
            return True
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        """List available models."""
        try:
            response = await self.client.list()
            return [model["name"] for model in response.get("models", [])]
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []


# Default instance
llm_client = LLMClient()
