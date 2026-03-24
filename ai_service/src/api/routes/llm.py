"""
LLM Configuration API Routes.
Endpoints for managing LLM providers, user API keys, and model preferences.
"""

import logging
from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from ...generation.llm_client import llm_client
from ...generation.openrouter_client import OPENROUTER_MODELS, OpenRouterClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/llm", tags=["LLM Configuration"])


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================


class LLMProviderStatus(BaseModel):
    """Status of LLM providers."""

    model_config = ConfigDict(populate_by_name=True)

    openrouter: dict
    gemini: dict
    ollama: dict
    primary: Optional[str]


class ValidateKeyRequest(BaseModel):
    """Request to validate an OpenRouter API key."""

    model_config = ConfigDict(populate_by_name=True)

    api_key: str = Field(..., alias="apiKey", description="OpenRouter API key to validate")


class ValidateKeyResponse(BaseModel):
    """Response from key validation."""

    model_config = ConfigDict(populate_by_name=True)

    valid: bool
    error: Optional[str] = None
    model_count: Optional[int] = Field(None, alias="modelCount")


class TestGenerationRequest(BaseModel):
    """Request to test generation with a specific key."""

    model_config = ConfigDict(populate_by_name=True)

    api_key: str = Field(..., alias="apiKey", description="OpenRouter API key")
    model: str = Field(default="nvidia/nemotron-3-nano-30b-a3b:free", description="Model to use")
    prompt: str = Field(default="Say hello in one sentence.", description="Test prompt")


class TestGenerationResponse(BaseModel):
    """Response from test generation."""

    model_config = ConfigDict(populate_by_name=True)

    success: bool
    response: Optional[str] = None
    model: Optional[str] = None
    error: Optional[str] = None


class OpenRouterModel(BaseModel):
    """OpenRouter model info."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    description: Optional[str] = None
    pricing: Optional[dict] = None


class ModelListRequest(BaseModel):
    """Request to list models with an optional API key."""

    model_config = ConfigDict(populate_by_name=True)

    api_key: Optional[str] = Field(None, alias="apiKey")


# ============================================================================
# ENDPOINTS
# ============================================================================


@router.get("/status", response_model=LLMProviderStatus)
async def get_llm_status() -> LLMProviderStatus:
    """
    Get the status of all LLM providers.

    Returns which providers are available and which is currently primary.
    """
    status = await llm_client.get_provider_status()
    return LLMProviderStatus(**status)


@router.get("/models/popular")
async def get_popular_models() -> dict[str, Any]:
    """
    Get list of popular OpenRouter models.

    Returns a curated list of recommended models including free options.
    """
    return {
        "models": [
            {"id": model_id, "name": display_name}
            for model_id, display_name in OPENROUTER_MODELS.items()
        ]
    }


@router.get("/models/all")
async def get_all_models(api_key: Optional[str] = None) -> dict[str, Any]:
    """
    Get all available OpenRouter models.

    Optionally provide an API key to get personalized model list.
    """
    try:
        client = OpenRouterClient(api_key=api_key) if api_key else OpenRouterClient()

        if not await client.is_available():
            return {"models": [], "error": "OpenRouter API not available. Check API key."}

        models = await client.list_models()

        # Format response
        formatted_models = []
        for model in models[:100]:  # Limit to 100 models
            formatted_models.append(
                {
                    "id": model.get("id"),
                    "name": model.get("name", model.get("id")),
                    "description": model.get("description"),
                    "context_length": model.get("context_length"),
                    "pricing": model.get("pricing"),
                }
            )

        return {"models": formatted_models}

    except Exception as e:
        logger.error(f"Failed to fetch OpenRouter models: {e}")
        return {"models": [], "error": str(e)}


@router.post("/models/all")
async def post_all_models(request: ModelListRequest) -> dict[str, Any]:
    """POST variant to avoid putting API keys into query strings."""
    return await get_all_models(api_key=request.api_key)


@router.get("/models/free")
async def get_free_models(api_key: Optional[str] = None) -> dict[str, Any]:
    """
    Get all FREE OpenRouter models.

    Fetches models from OpenRouter and filters to only include free models
    (where both prompt and completion pricing are "0").

    Args:
        api_key: Optional OpenRouter API key for authentication

    Returns:
        List of free models with their details
    """
    try:
        client = OpenRouterClient(api_key=api_key) if api_key else OpenRouterClient()

        if not await client.is_available():
            return {"models": [], "error": "OpenRouter API not available. Check API key."}

        all_models = await client.list_models()

        # Filter to only free models (pricing.prompt == "0" and pricing.completion == "0")
        free_models = []
        for model in all_models:
            pricing = model.get("pricing", {})
            prompt_price = pricing.get("prompt", "1")
            completion_price = pricing.get("completion", "1")

            # Check if both prices are "0" or 0 (free)
            is_free = (str(prompt_price) == "0" or prompt_price == 0) and (
                str(completion_price) == "0" or completion_price == 0
            )

            if is_free:
                free_models.append(
                    {
                        "id": model.get("id"),
                        "name": model.get("name", model.get("id")),
                        "description": model.get("description"),
                        "context_length": model.get("context_length"),
                        "pricing": pricing,
                        "top_provider": model.get("top_provider"),
                    }
                )

        # Sort by name for easier browsing
        free_models.sort(key=lambda x: x.get("name", "").lower())

        logger.info(f"Found {len(free_models)} free models from OpenRouter")
        return {"models": free_models, "count": len(free_models)}

    except Exception as e:
        logger.error(f"Failed to fetch free OpenRouter models: {e}")
        return {"models": [], "error": str(e)}


@router.post("/models/free")
async def post_free_models(request: ModelListRequest) -> dict[str, Any]:
    """POST variant to avoid putting API keys into query strings."""
    return await get_free_models(api_key=request.api_key)


@router.post("/validate-key", response_model=ValidateKeyResponse)
async def validate_openrouter_key(request: ValidateKeyRequest) -> ValidateKeyResponse:
    """
    Validate an OpenRouter API key.

    Tests the key by making a request to the OpenRouter API.
    """
    try:
        client = OpenRouterClient(api_key=request.api_key)
        is_valid = await client.is_available()

        if is_valid:
            models = await client.list_models()
            return ValidateKeyResponse(valid=True, model_count=len(models))
        else:
            return ValidateKeyResponse(valid=False, error="Invalid API key or API not accessible")

    except Exception as e:
        logger.error(f"Key validation failed: {e}")
        return ValidateKeyResponse(valid=False, error=str(e))


@router.post("/test-generation", response_model=TestGenerationResponse)
async def test_generation(request: TestGenerationRequest) -> TestGenerationResponse:
    """
    Test generation with a specific OpenRouter API key and model.

    Useful for users to verify their key works before saving.
    """
    try:
        client = OpenRouterClient(
            api_key=request.api_key,
            model=request.model,
        )

        response = await client.generate(
            prompt=request.prompt,
            max_tokens=100,
        )

        return TestGenerationResponse(
            success=True,
            response=response,
            model=request.model,
        )

    except Exception as e:
        logger.error(f"Test generation failed: {e}")
        return TestGenerationResponse(
            success=False,
            error=str(e),
        )


@router.get("/health")
async def llm_health() -> dict[str, Any]:
    """
    Quick health check for LLM providers.
    """
    try:
        is_available = await llm_client.is_available()
        status = await llm_client.get_provider_status()

        return {
            "healthy": is_available,
            "primary_provider": status.get("primary"),
            "providers": {
                "openrouter": status.get("openrouter", {}).get("available", False),
                "gemini": status.get("gemini", {}).get("available", False),
                "ollama": status.get("ollama", {}).get("available", False),
            },
        }
    except Exception as e:
        return {
            "healthy": False,
            "error": str(e),
        }
