"""
Gemini LLM client wrapper.
Provides async interface for Google Gemini API inference.
"""

import asyncio
import logging
from typing import AsyncIterator, Optional

import google.generativeai as genai
from google.generativeai.types import GenerateContentResponse

from ..config.settings import settings

logger = logging.getLogger(__name__)


class GeminiClient:
    """
    Async wrapper for Google Gemini LLM inference.
    Supports both streaming and non-streaming generation.
    """

    def __init__(
        self,
        api_key: str = None,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        """
        Initialize Gemini client.

        Args:
            api_key: Gemini API key
            model: Gemini model name
            temperature: Sampling temperature
            max_tokens: Maximum output tokens
        """
        self.api_key = api_key or settings.gemini_api_key
        self.model_name = model or settings.gemini_model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._model = None
        self._configured = False

    def _configure(self):
        """Configure the Gemini API."""
        if not self._configured and self.api_key:
            genai.configure(api_key=self.api_key)
            self._configured = True

    @property
    def model(self):
        """Get Gemini model instance."""
        if self._model is None:
            self._configure()
            self._model = genai.GenerativeModel(self.model_name)
        return self._model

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
        try:
            logger.debug(f"Gemini.generate() called with model={model or self.model_name}")
            # Build the full prompt with system instruction
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"

            # Use specific model if provided
            gen_model = self.model
            if model and model != self.model_name:
                logger.debug(f"Using override model: {model}")
                gen_model = genai.GenerativeModel(model)

            # Configure generation
            generation_config = genai.types.GenerationConfig(
                temperature=temperature or self.temperature,
                max_output_tokens=max_tokens or self.max_tokens,
            )

            logger.debug(f"Calling Gemini API with prompt length: {len(full_prompt)}")
            # Run in executor to avoid blocking
            loop = asyncio.get_event_loop()
            response: GenerateContentResponse = await loop.run_in_executor(
                None,
                lambda: gen_model.generate_content(
                    full_prompt,
                    generation_config=generation_config,
                ),
            )

            logger.debug(f"Gemini response received: {response is not None}")
            if response and hasattr(response, 'text'):
                logger.debug(f"Gemini extracted text length: {len(response.text) if response.text else 0}")
                return response.text
            else:
                logger.warning(f"Gemini response has no text attribute or is None")
                return ""

        except Exception as e:
            logger.error(f"Gemini generation failed: {type(e).__name__}: {e}", exc_info=True)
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
        try:
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"

            gen_model = self.model
            if model and model != self.model_name:
                gen_model = genai.GenerativeModel(model)

            generation_config = genai.types.GenerationConfig(
                temperature=temperature or self.temperature,
            )

            # Run streaming in executor
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: gen_model.generate_content(
                    full_prompt,
                    generation_config=generation_config,
                    stream=True,
                ),
            )

            for chunk in response:
                if chunk.text:
                    yield chunk.text

        except Exception as e:
            logger.error(f"Gemini streaming failed: {e}")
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
        try:
            gen_model = self.model
            if model and model != self.model_name:
                gen_model = genai.GenerativeModel(model)

            # Convert messages to Gemini format
            # Gemini uses 'user' and 'model' roles
            gemini_history = []
            system_instruction = None

            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")

                if role == "system":
                    system_instruction = content
                elif role == "assistant":
                    gemini_history.append({"role": "model", "parts": [content]})
                else:
                    gemini_history.append({"role": "user", "parts": [content]})

            # Start chat with history (excluding the last user message)
            if gemini_history:
                last_message = gemini_history[-1]
                history = gemini_history[:-1] if len(gemini_history) > 1 else []

                # Create chat with system instruction if provided
                if system_instruction:
                    gen_model = genai.GenerativeModel(
                        model or self.model_name,
                        system_instruction=system_instruction,
                    )

                chat = gen_model.start_chat(history=history)

                generation_config = genai.types.GenerationConfig(
                    temperature=temperature or self.temperature,
                )

                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: chat.send_message(
                        last_message["parts"][0],
                        generation_config=generation_config,
                    ),
                )

                return response.text
            else:
                return ""

        except Exception as e:
            logger.error(f"Gemini chat failed: {e}")
            raise

    async def is_available(self) -> bool:
        """Check if Gemini API is available."""
        if not self.api_key:
            logger.debug("Gemini API key not configured")
            return False
        # Gemini is considered available if API key is set
        # We'll catch real errors during actual generation
        logger.debug(f"Gemini available (API key configured). Model: {self.model_name}")
        return True


# Default instance
gemini_client = GeminiClient()
