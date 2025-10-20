"""LLM factory and utilities"""

import logging
from typing import Literal, Optional

import httpx

from app.core.config import AppSettings

logger = logging.getLogger(__name__)

OLLAMA_SAMPLE_MODELS = [
    {
        "name": "nomic-embed-text:latest",
        "model": "nomic-embed-text:latest",
        "modified_at": "2025-10-18T07:30:32.318895985Z",
        "size": 274302450,
        "digest": "0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f",
        "details": {
            "parameter_size": "137M",
            "quantization_level": "F16",
        },
    },
    {
        "name": "gpt-oss:20b",
        "model": "gpt-oss:20b",
        "modified_at": "2025-10-18T07:30:23.441117754Z",
        "size": 13793441244,
        "digest": "17052f91a42e97930aa6e28a6c6c06a983e6a58dbb00434885a0cf5313e376f7",
        "details": {
            "parameter_size": "20.9B",
            "quantization_level": "MXFP4",
        },
    },
]

GEMINI_SAMPLE_MODELS = [
    {
        "name": "models/gemini-2.5-flash",
        "displayName": "Gemini 2.5 Flash",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 65_536,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.5-pro",
        "displayName": "Gemini 2.5 Pro",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 65_536,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.0-flash",
        "displayName": "Gemini 2.0 Flash",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 8_192,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.0-flash-001",
        "displayName": "Gemini 2.0 Flash 001",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 8_192,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.0-flash-lite-001",
        "displayName": "Gemini 2.0 Flash-Lite 001",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 8_192,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.0-flash-lite",
        "displayName": "Gemini 2.0 Flash-Lite",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 8_192,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.0-flash-preview-image-generation",
        "displayName": "Gemini 2.0 Flash Preview Image Generation",
        "inputTokenLimit": 32_768,
        "outputTokenLimit": 8_192,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/gemini-2.5-flash-lite",
        "displayName": "Gemini 2.5 Flash-Lite",
        "inputTokenLimit": 1_048_576,
        "outputTokenLimit": 65_536,
        "supportedGenerationMethods": [
            "generateContent",
            "countTokens",
            "createCachedContent",
            "batchGenerateContent",
        ],
    },
    {
        "name": "models/embedding-001",
        "displayName": "Embedding 001",
        "inputTokenLimit": 2_048,
        "outputTokenLimit": 1,
        "supportedGenerationMethods": ["embedContent"],
    },
    {
        "name": "models/text-embedding-004",
        "displayName": "Text Embedding 004",
        "inputTokenLimit": 2_048,
        "outputTokenLimit": 1,
        "supportedGenerationMethods": ["embedContent"],
    },
]


def _normalise_model_name(candidate: Optional[str]) -> Optional[str]:
    """Strip whitespace and coerce blank strings to ``None``."""
    if candidate is None:
        return None
    name = str(candidate).strip()
    return name or None


def _fallback_ollama_model() -> Optional[str]:
    """Return the first usable model identifier from fallback data."""
    for entry in OLLAMA_SAMPLE_MODELS:
        candidate = _normalise_model_name(
            entry.get("model") or entry.get("name") or entry.get("id")
        )
        if candidate:
            return candidate
    return None


def _ollama_fallback(settings: AppSettings) -> list[dict]:
    """Provide a fallback entry when Ollama discovery fails."""
    results: list[dict] = []

    if settings.ollama_default_model:
        model_name = settings.ollama_default_model
        results.append(
            {
                "id": model_name,
                "name": model_name,
                "size_bytes": None,
                "parameter_size": None,
                "quantization": None,
                "modified_at": None,
                "digest": None,
                "type": "chat",
                "provider": "ollama",
                "source": "fallback-config",
                "available": True,
                "note": "Configured via OLLAMA_LLM environment variable.",
            }
        )

    if not results:
        for sample in OLLAMA_SAMPLE_MODELS:
            results.append(
                {
                    "id": sample.get("digest") or sample["name"],
                    "name": sample["name"],
                    "size_bytes": sample.get("size"),
                    "parameter_size": sample.get("details", {}).get("parameter_size"),
                    "quantization": sample.get("details", {}).get("quantization_level"),
                    "modified_at": sample.get("modified_at"),
                    "digest": sample.get("digest"),
                    "type": "embedding"
                    if "embed" in sample["name"].lower()
                    else "chat",
                    "provider": "ollama",
                    "source": "sample-data",
                    "available": False,
                    "note": (
                        "Sample data loaded from user_request.md; start Ollama or set OLLAMA_LLM "
                        "to list live models."
                    ),
                }
            )

    if not results:
        placeholder = "Set OLLAMA_LLM in .env"
        results.append(
            {
                "id": placeholder,
                "name": placeholder,
                "size_bytes": None,
                "parameter_size": None,
                "quantization": None,
                "modified_at": None,
                "digest": None,
                "type": "chat",
                "provider": "ollama",
                "source": "fallback",
                "available": False,
                "note": (
                    "Returned from fallback; update OLLAMA_LLM or ensure the Ollama service is reachable."
                ),
            }
        )

    return results


def _gemini_fallback(settings: AppSettings) -> list[dict]:
    """Provide a fallback entry when Gemini discovery fails."""
    results: list[dict] = []

    if settings.gemini_default_model:
        model_name = settings.gemini_default_model
        results.append(
            {
                "id": model_name,
                "name": model_name,
                "supported_generation_methods": [],
                "input_token_limit": None,
                "output_token_limit": None,
                "type": "chat",
                "provider": "gemini",
                "source": "fallback-config",
                "available": True,
                "note": "Configured via GEMINI_LLM environment variable.",
            }
        )

    if not results:
        for sample in GEMINI_SAMPLE_MODELS:
            results.append(
                {
                    "id": sample["name"],
                    "name": sample.get("displayName") or sample["name"],
                    "supported_generation_methods": sample.get(
                        "supportedGenerationMethods", []
                    ),
                    "input_token_limit": sample.get("inputTokenLimit"),
                    "output_token_limit": sample.get("outputTokenLimit"),
                    "type": "embedding"
                    if "embed" in sample["name"].lower()
                    else "chat",
                    "provider": "gemini",
                    "source": "sample-data",
                    "available": False,
                    "note": (
                        "Sample data loaded from user_request.md; supply GOOGLE_API_KEY "
                        "or set GEMINI_LLM to list live models."
                    ),
                }
            )

    if not results:
        placeholder = "Set GEMINI_LLM in .env"
        results.append(
            {
                "id": placeholder,
                "name": placeholder,
                "supported_generation_methods": [],
                "input_token_limit": None,
                "output_token_limit": None,
                "type": "chat",
                "provider": "gemini",
                "source": "fallback",
                "available": False,
                "note": (
                    "Returned from fallback; provide GOOGLE_API_KEY or configure GEMINI_LLM to list real models."
                ),
            }
        )

    return results


async def fetch_ollama_models(settings: AppSettings) -> list[dict]:
    """Fetch available Ollama models (with graceful fallback)."""
    if not settings.ollama_base_url:
        return _ollama_fallback(settings)

    try:
        async with httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=2),
        ) as client:
            url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
            response = await client.get(url, timeout=5.0)
            response.raise_for_status()
            models_data = response.json().get("models", [])
    except (httpx.RequestError, httpx.HTTPStatusError):
        logger.warning("Failed to fetch Ollama models; using fallback data.")
        return _ollama_fallback(settings)

    normalized_models: list[dict] = []
    for model in models_data:
        model_name = model.get("name") or model.get("model")
        if not model_name:
            continue

        model_identifier = str(model_name)
        lower_name = model_identifier.lower()
        model_type = (
            "embedding"
            if ("embed" in lower_name or "embedding" in lower_name)
            else "chat"
        )

        normalized_models.append(
            {
                "id": model.get("digest") or model_identifier,
                "name": model_identifier,
                "size_bytes": model.get("size"),
                "parameter_size": model.get("details", {}).get("parameter_size"),
                "quantization": model.get("details", {}).get("quantization_level"),
                "modified_at": model.get("modified_at"),
                "digest": model.get("digest"),
                "type": model_type,
                "provider": "ollama",
                "source": "ollama",
            }
        )

    if not normalized_models:
        return _ollama_fallback(settings)

    return normalized_models


async def fetch_gemini_models(
    settings: AppSettings, override_api_key: Optional[str] = None
) -> list[dict]:
    """Fetch available Gemini models (with graceful fallback)."""
    gemini_api_key = override_api_key or settings.gemini_api_key
    if not gemini_api_key:
        return _gemini_fallback(settings)

    try:
        async with httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=2),
        ) as client:
            url = "https://generativelanguage.googleapis.com/v1/models"
            headers = {"x-goog-api-key": gemini_api_key}
            response = await client.get(url, headers=headers, timeout=5.0)
            response.raise_for_status()
            models_data = response.json().get("models", [])
    except (httpx.RequestError, httpx.HTTPStatusError):
        logger.warning("Failed to fetch Gemini models; using fallback data.")
        return _gemini_fallback(settings)

    normalized_models: list[dict] = []
    for model in models_data:
        raw_methods = model.get("supportedGenerationMethods") or model.get(
            "supported_generation_methods"
        ) or []
        supported_methods = [
            str(method) for method in raw_methods if isinstance(method, str)
        ]
        lower_methods = {method.lower() for method in supported_methods}

        display_name = model.get("displayName")
        raw_name = model.get("name")
        combined_label = " ".join(
            part for part in [str(raw_name or ""), str(display_name or "")] if part
        ).strip()
        lower_label = combined_label.lower()

        is_embedding = (
            any("embed" in method for method in lower_methods)
            or "embed" in lower_label
            or "embedding" in lower_label
        )

        has_generation_method = any(
            method in lower_methods for method in ("generatecontent", "generatetext")
        )

        if (
            not is_embedding
            and settings.gemini_require_generate_content
            and not has_generation_method
        ):
            continue

        normalized_models.append(
            {
                "id": raw_name,
                "name": display_name or raw_name,
                "supported_generation_methods": supported_methods,
                "input_token_limit": model.get("inputTokenLimit"),
                "output_token_limit": model.get("outputTokenLimit"),
                "type": "embedding" if is_embedding else "chat",
                "provider": "gemini",
                "source": "gemini",
            }
        )

    if not normalized_models:
        return _gemini_fallback(settings)

    return normalized_models


def compute_available_providers(
    settings: AppSettings, override_gemini_api_key: Optional[str]
) -> list[str]:
    """Compute list of available providers"""
    providers: list[str] = []

    if settings.ollama_base_url or settings.ollama_default_model or OLLAMA_SAMPLE_MODELS:
        providers.append("ollama")

    if (
        override_gemini_api_key
        or settings.gemini_api_key
        or settings.gemini_default_model
        or GEMINI_SAMPLE_MODELS
    ):
        providers.append("gemini")

    return providers


def resolve_provider_and_model(
    provider: Optional[Literal["ollama", "gemini"]],
    model: Optional[str],
    settings: AppSettings,
    api_key_override: Optional[str],
) -> tuple[str, str]:
    """
    Resolve provider and model from request or defaults.

    Returns:
        Tuple of (provider, model)
    """
    resolved_provider = provider or settings.primary_llm_provider

    if resolved_provider not in {"ollama", "gemini"}:
        raise ValueError(f"Unsupported provider '{resolved_provider}'")

    # Attempt to use the resolved provider
    if resolved_provider == "ollama":
        resolved_model = _normalise_model_name(model) or _normalise_model_name(
            settings.ollama_default_model
        )
        if resolved_model:
            return "ollama", resolved_model

        fallback_model = _fallback_ollama_model()
        if fallback_model:
            logger.warning(
                "No Ollama default model configured; using fallback model %s. "
                "Set OLLAMA_LLM to silence this warning.",
                fallback_model,
            )
            return "ollama", fallback_model

    elif resolved_provider == "gemini":
        resolved_model = _normalise_model_name(model) or _normalise_model_name(
            settings.gemini_default_model
        )
        if resolved_model and (api_key_override or settings.gemini_api_key):
            return "gemini", resolved_model

    # If the requested/primary provider failed, try the other one as a fallback,
    # but only if no provider was explicitly requested.
    if not provider:
        if resolved_provider == "gemini":  # Primary was Gemini, it failed, try Ollama
            fallback_model = settings.ollama_default_model
            if fallback_model:
                return "ollama", fallback_model
        elif resolved_provider == "ollama":  # Primary was Ollama, it failed, try Gemini
            fallback_model = settings.gemini_default_model
            if fallback_model and (api_key_override or settings.gemini_api_key):
                return "gemini", fallback_model

    # If we are here, everything failed.
    # Give a specific error message based on what we tried.
    if resolved_provider == "gemini":
        raise ValueError(
            "Gemini is configured as the provider, but the API key is missing or no model is set."
        )
    if resolved_provider == "ollama":
        raise ValueError(
            "Ollama is configured as the provider, but no default model is set."
        )

    raise ValueError("No LLM provider is configured correctly.")
