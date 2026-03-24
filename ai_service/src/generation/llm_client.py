"""
Unified LLM client with OpenRouter as primary, Gemini as fallback 1, and Ollama as fallback 2.
Provides async interface for LLM inference with automatic failover.
"""

import logging
from dataclasses import dataclass
from typing import AsyncIterator, Optional

import ollama

from ..config.settings import settings
from .gemini_client import GeminiClient
from .openrouter_client import OpenRouterClient

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Response from LLM generation."""

    content: str
    model: str
    provider: str = "openrouter"  # "openrouter", "gemini", or "ollama"
    total_duration: Optional[int] = None  # nanoseconds (ollama only)
    prompt_eval_count: Optional[int] = None
    eval_count: Optional[int] = None

    @property
    def tokens_per_second(self) -> Optional[float]:
        if self.total_duration and self.eval_count:
            return self.eval_count / (self.total_duration / 1e9)
        return None


class LLMClient:
    """
    Unified LLM client with OpenRouter as primary, Gemini as fallback 1, and Ollama as fallback 2.
    Automatically falls back through the chain if any provider fails.

    Supports per-request override of provider and model through user preferences.
    """

    def __init__(
        self,
        openrouter_api_key: str = None,
        openrouter_model: str = None,
        gemini_api_key: str = None,
        gemini_model: str = None,
        ollama_model: str = None,
        ollama_host: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        """
        Initialize unified LLM client.

        Args:
            openrouter_api_key: OpenRouter API key
            openrouter_model: OpenRouter model name (primary)
            gemini_api_key: Gemini API key
            gemini_model: Gemini model name (fallback 1)
            ollama_model: Ollama model name (fallback 2)
            ollama_host: Ollama server host
            temperature: Sampling temperature
            max_tokens: Maximum output tokens
        """
        self.openrouter_api_key = openrouter_api_key or settings.openrouter_api_key
        self.openrouter_model = openrouter_model or settings.openrouter_model
        self.gemini_api_key = gemini_api_key or settings.gemini_api_key
        self.gemini_model = gemini_model or settings.gemini_model
        self.ollama_model = ollama_model or settings.ollama_model
        self.ollama_host = ollama_host or settings.ollama_host
        self.temperature = temperature
        self.max_tokens = max_tokens

        # Clients
        self._openrouter_client: Optional[OpenRouterClient] = None
        self._gemini_client: Optional[GeminiClient] = None
        self._ollama_client = None

        # Track availability
        self._openrouter_available: Optional[bool] = None
        self._gemini_available: Optional[bool] = None

    @property
    def openrouter(self) -> OpenRouterClient:
        """Get OpenRouter client."""
        if self._openrouter_client is None:
            self._openrouter_client = OpenRouterClient(
                api_key=self.openrouter_api_key,
                model=self.openrouter_model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        return self._openrouter_client

    @property
    def gemini(self) -> GeminiClient:
        """Get Gemini client."""
        if self._gemini_client is None:
            self._gemini_client = GeminiClient(
                api_key=self.gemini_api_key,
                model=self.gemini_model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        return self._gemini_client

    @property
    def ollama(self):
        """Get Ollama async client."""
        if self._ollama_client is None:
            self._ollama_client = ollama.AsyncClient(host=self.ollama_host)
        return self._ollama_client

    async def _is_openrouter_available(self) -> bool:
        """Check if OpenRouter is available and configured."""
        if not self.openrouter_api_key:
            return False
        if self._openrouter_available is not None:
            return self._openrouter_available
        try:
            self._openrouter_available = await self.openrouter.is_available()
            return self._openrouter_available
        except Exception:
            self._openrouter_available = False
            return False

    async def _is_gemini_available(self) -> bool:
        """Check if Gemini is available and configured."""
        logger.debug(f"Checking Gemini availability. API Key set: {bool(self.gemini_api_key)}")
        if not self.gemini_api_key:
            logger.warning("Gemini API key not configured, skipping Gemini")
            return False
        if self._gemini_available is not None:
            logger.debug(f"Gemini cached availability: {self._gemini_available}")
            return self._gemini_available
        try:
            self._gemini_available = await self.gemini.is_available()
            logger.debug(f"Gemini availability check result: {self._gemini_available}")
            return self._gemini_available
        except Exception as e:
            logger.error(f"Gemini availability check failed: {type(e).__name__}: {e}", exc_info=True)
            self._gemini_available = False
            return False

    async def _generate_with_ollama(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None,
    ) -> LLMResponse:
        """Generate using Ollama (fallback 2)."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            logger.debug(f"Ollama: Using model {self.ollama_model} at {self.ollama_host}")
            response = await self.ollama.chat(
                model=self.ollama_model,
                messages=messages,
                options={
                    "temperature": temperature or self.temperature,
                    "num_predict": max_tokens or self.max_tokens,
                },
            )
            logger.debug(f"Ollama response received: {response is not None}")
            content = response["message"]["content"]
            logger.debug(f"Ollama extracted content length: {len(content) if content else 0}")

            return LLMResponse(
                content=content,
                model=response.get("model", self.ollama_model),
                provider="ollama",
                total_duration=response.get("total_duration"),
                prompt_eval_count=response.get("prompt_eval_count"),
                eval_count=response.get("eval_count"),
            )
        except Exception as e:
            logger.error(f"Ollama generation error: {type(e).__name__}: {e}")
            raise

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None,
        model: str = None,
        provider: str = None,
        user_openrouter_key: str = None,
    ) -> LLMResponse:
        """
        Generate text from prompt. Uses OpenRouter first, falls back to Gemini, then Ollama.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override temperature
            max_tokens: Override max tokens
            model: Override model
            provider: Force specific provider ("openrouter", "gemini", "ollama")
            user_openrouter_key: User's own OpenRouter API key (overrides default)

        Returns:
            LLMResponse with generated text
        """
        # If user provides their own OpenRouter key, use it
        if user_openrouter_key:
            try:
                user_client = OpenRouterClient(
                    api_key=user_openrouter_key,
                    model=model or self.openrouter_model,
                    temperature=temperature or self.temperature,
                    max_tokens=max_tokens or self.max_tokens,
                )
                content = await user_client.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    model=model,
                )
                return LLMResponse(
                    content=content,
                    model=model or self.openrouter_model,
                    provider="openrouter",
                )
            except Exception as e:
                logger.warning(f"User OpenRouter key failed: {e}")
                # Fall through to default providers

        # Force specific provider if requested
        if provider == "openrouter":
            content = await self.openrouter.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                model=model,
            )
            return LLMResponse(
                content=content,
                model=model or self.openrouter_model,
                provider="openrouter",
            )
        elif provider == "gemini":
            content = await self.gemini.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return LLMResponse(
                content=content,
                model=self.gemini_model,
                provider="gemini",
            )
        elif provider == "ollama":
            return await self._generate_with_ollama(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )

        # Try OpenRouter first (PRIMARY - FREE UNLIMITED with openrouter/free)
        # Skip if no API key configured (to avoid auth errors)
        if self.openrouter_api_key and await self._is_openrouter_available():
            try:
                logger.debug("Attempting OpenRouter generation (FREE UNLIMITED - openrouter/free)...")
                content = await self.openrouter.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    model=model,
                )
                logger.debug(f"OpenRouter returned content of length: {len(content) if content else 0}")
                if not content or not content.strip():
                    logger.warning("OpenRouter returned empty content, falling back to Gemini")
                else:
                    return LLMResponse(
                        content=content,
                        model=model or self.openrouter_model,
                        provider="openrouter",
                    )
            except Exception as e:
                logger.warning(f"OpenRouter generation failed: {type(e).__name__}: {e}")
                logger.debug("Falling back to Gemini")
        else:
            logger.debug(f"Skipping OpenRouter (key set: {bool(self.openrouter_api_key)})")

        # Fallback 1: Try Gemini (FREE tier, 15 req/min)
        logger.debug("Attempting Gemini generation (FREE tier)...")
        if await self._is_gemini_available():
            try:
                logger.debug("Gemini is available, attempting generation...")
                content = await self.gemini.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                logger.debug(f"Gemini returned content of length: {len(content) if content else 0}")
                if not content or not content.strip():
                    logger.warning("Gemini returned empty content, falling back to Ollama")
                else:
                    return LLMResponse(
                        content=content,
                        model=self.gemini_model,
                        provider="gemini",
                    )
            except Exception as e:
                logger.warning(f"Gemini generation failed: {type(e).__name__}: {e}")
                logger.debug("Falling back to Ollama")
        else:
            logger.debug("Gemini is not available, skipping to Ollama")

        # Fallback 2: Try Ollama (LOCAL, NO RATE LIMITS)
        try:
            logger.debug("Attempting Ollama generation (LOCAL, unlimited)...")
            response = await self._generate_with_ollama(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            logger.debug(f"Ollama returned content of length: {len(response.content) if response.content else 0}")
            return response
        except Exception as e:
            logger.error(f"All LLM providers failed. Ollama error: {type(e).__name__}: {e}")
            raise

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = None,
        model: str = None,
        provider: str = None,
        user_openrouter_key: str = None,
    ) -> AsyncIterator[str]:
        """
        Generate text with streaming output.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override temperature
            model: Override model
            provider: Force specific provider
            user_openrouter_key: User's own OpenRouter API key

        Yields:
            Text chunks as they are generated
        """
        # If user provides their own OpenRouter key, use it
        if user_openrouter_key:
            try:
                user_client = OpenRouterClient(
                    api_key=user_openrouter_key,
                    model=model or self.openrouter_model,
                    temperature=temperature or self.temperature,
                )
                async for chunk in user_client.generate_stream(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    model=model,
                ):
                    yield chunk
                return
            except Exception as e:
                logger.warning(f"User OpenRouter streaming failed: {e}")

        # Try OpenRouter first (primary)
        if await self._is_openrouter_available():
            try:
                async for chunk in self.openrouter.generate_stream(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    model=model,
                ):
                    yield chunk
                return
            except Exception as e:
                logger.warning(f"OpenRouter streaming failed, falling back to Gemini: {e}")

        # Fallback 1: Try Gemini
        if await self._is_gemini_available():
            try:
                async for chunk in self.gemini.generate_stream(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                ):
                    yield chunk
                return
            except Exception as e:
                logger.warning(f"Gemini streaming failed, falling back to Ollama: {e}")

        # Fallback 2: Ollama
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            stream = await self.ollama.chat(
                model=self.ollama_model,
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
        self,
        messages: list[dict],
        temperature: float = None,
        model: str = None,
        provider: str = None,
        user_openrouter_key: str = None,
    ) -> LLMResponse:
        """
        Multi-turn chat with message history.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Override temperature
            model: Override model
            provider: Force specific provider
            user_openrouter_key: User's own OpenRouter API key

        Returns:
            LLMResponse with generated reply
        """
        # If user provides their own OpenRouter key, use it
        if user_openrouter_key:
            try:
                user_client = OpenRouterClient(
                    api_key=user_openrouter_key,
                    model=model or self.openrouter_model,
                    temperature=temperature or self.temperature,
                )
                content = await user_client.chat(
                    messages=messages,
                    temperature=temperature,
                    model=model,
                )
                return LLMResponse(
                    content=content,
                    model=model or self.openrouter_model,
                    provider="openrouter",
                )
            except Exception as e:
                logger.warning(f"User OpenRouter chat failed: {e}")

        # Try OpenRouter first (primary)
        if await self._is_openrouter_available():
            try:
                content = await self.openrouter.chat(
                    messages=messages,
                    temperature=temperature,
                    model=model,
                )
                return LLMResponse(
                    content=content,
                    model=model or self.openrouter_model,
                    provider="openrouter",
                )
            except Exception as e:
                logger.warning(f"OpenRouter chat failed, falling back to Gemini: {e}")

        # Fallback 1: Try Gemini
        if await self._is_gemini_available():
            try:
                content = await self.gemini.chat(
                    messages=messages,
                    temperature=temperature,
                )
                return LLMResponse(
                    content=content,
                    model=self.gemini_model,
                    provider="gemini",
                )
            except Exception as e:
                logger.warning(f"Gemini chat failed, falling back to Ollama: {e}")

        # Fallback 2: Try Ollama
        try:
            response = await self.ollama.chat(
                model=self.ollama_model,
                messages=messages,
                options={"temperature": temperature or self.temperature},
            )

            return LLMResponse(
                content=response["message"]["content"],
                model=response.get("model", self.ollama_model),
                provider="ollama",
                total_duration=response.get("total_duration"),
                prompt_eval_count=response.get("prompt_eval_count"),
                eval_count=response.get("eval_count"),
            )

        except Exception as e:
            logger.error(f"LLM chat failed: {e}")
            raise

    async def is_available(self) -> bool:
        """Check if any LLM backend is available."""
        # Check OpenRouter
        openrouter_ok = await self._is_openrouter_available()
        if openrouter_ok:
            return True

        # Check Gemini
        gemini_ok = await self._is_gemini_available()
        if gemini_ok:
            return True

        # Check Ollama
        try:
            await self.ollama.list()
            return True
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        """List available models from Ollama."""
        try:
            response = await self.ollama.list()
            return [model["name"] for model in response.get("models", [])]
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []

    async def get_provider_status(self) -> dict:
        """Get status of all providers."""
        openrouter_ok = await self._is_openrouter_available()
        gemini_ok = await self._is_gemini_available()

        ollama_ok = False
        try:
            await self.ollama.list()
            ollama_ok = True
        except Exception:
            pass

        # Determine primary based on availability chain
        primary = None
        if openrouter_ok:
            primary = "openrouter"
        elif gemini_ok:
            primary = "gemini"
        elif ollama_ok:
            primary = "ollama"

        return {
            "openrouter": {
                "available": openrouter_ok,
                "model": self.openrouter_model,
            },
            "gemini": {
                "available": gemini_ok,
                "model": self.gemini_model,
            },
            "ollama": {
                "available": ollama_ok,
                "model": self.ollama_model,
                "host": self.ollama_host,
            },
            "primary": primary,
        }


# Default instance
llm_client = LLMClient()
