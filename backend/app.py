from __future__ import annotations

import asyncio
import json
import logging
import uuid
import os
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, Header, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama.chat_models import ChatOllama
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import AliasChoices, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Sample model metadata used as a fallback when live discovery fails.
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
        "supportedGenerationMethods": [
            "embedContent",
        ],
    },
    {
        "name": "models/text-embedding-004",
        "displayName": "Text Embedding 004",
        "inputTokenLimit": 2_048,
        "outputTokenLimit": 1,
        "supportedGenerationMethods": [
            "embedContent",
        ],
    },
]

# Ensure .env values are available even when running outside the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# --- Configuration ---


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8")

    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434",
        description="Base URL for the Ollama API server.",
    )
    ollama_keep_alive: str | None = Field(
        default="24h",
        description="How long Ollama keeps models in memory after the last request.",
        validation_alias=AliasChoices("OLLAMA_KEEP_ALIVE"),
    )
    gemini_api_key: str | None = Field(
        default=None,
        description="API key for the Gemini API.",
        validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )
    gemini_require_generate_content: bool = Field(
        default=True,
        description="Filter Gemini models to only include those that support 'generateContent' or 'generateText'.",
    )
    primary_llm_provider: Literal["ollama", "gemini"] = Field(
        default="ollama",
        description="Default provider to use when none is specified.",
        validation_alias=AliasChoices("PRIMARY_LLM_PROVIDER"),
    )
    ollama_default_model: str | None = Field(
        default=None,
        description="Default Ollama model when clients omit one.",
        validation_alias=AliasChoices("OLLAMA_LLM"),
    )
    gemini_default_model: str | None = Field(
        default=None,
        description="Default Gemini model when clients omit one.",
        validation_alias=AliasChoices("GEMINI_LLM"),
    )
    upload_dir: str = Field(
        default="data/uploads",
        description="Directory where uploaded source files are stored.",
        validation_alias=AliasChoices("UPLOAD_DIR"),
    )
    index_dir: str = Field(
        default="data/index",
        description="Directory used for persisted vector indices.",
        validation_alias=AliasChoices("INDEX_DIR"),
    )
    max_file_size_mb: int = Field(
        default=30,
        description="Maximum upload size in megabytes.",
        validation_alias=AliasChoices("MAX_FILE_SIZE_MB"),
    )
    chunk_size: int = Field(
        default=800,
        description="Approximate number of characters per chunk when indexing files.",
        validation_alias=AliasChoices("CHUNK_SIZE"),
    )
    chunk_overlap: int = Field(
        default=120,
        description="Number of characters to overlap between adjacent chunks.",
        validation_alias=AliasChoices("CHUNK_OVERLAP"),
    )

    def model_post_init(self, __context: object) -> None:
        """Ensure third-party clients pick up environment configuration."""
        if self.ollama_base_url:
            current_host = os.environ.get("OLLAMA_HOST")
            if current_host != self.ollama_base_url:
                os.environ["OLLAMA_HOST"] = self.ollama_base_url


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()

# --- API Fetchers ---


def _ollama_fallback(settings: AppSettings) -> list[dict]:
    """Return fallback Ollama models when live discovery is unavailable."""
    models: list[dict] = []

    if settings.ollama_default_model:
        default_model = settings.ollama_default_model
        models.append({
            "id": default_model,
            "name": default_model,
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
        })

    if not models:
        for sample in OLLAMA_SAMPLE_MODELS:
            sample_name = sample["name"]
            models.append({
                "id": sample.get("digest") or sample_name,
                "name": sample_name,
                "size_bytes": sample.get("size"),
                "parameter_size": sample.get("details", {}).get("parameter_size"),
                "quantization": sample.get("details", {}).get("quantization_level"),
                "modified_at": sample.get("modified_at"),
                "digest": sample.get("digest"),
                "type": "embedding" if "embed" in sample_name.lower() else "chat",
                "provider": "ollama",
                "source": "sample-data",
                "available": False,
                "note": (
                    "Sample data loaded from user_request.md; start Ollama or set "
                    "OLLAMA_LLM to list live models."
                ),
            })

    if not models:
        placeholder = "Set OLLAMA_LLM in .env"
        models.append({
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
        })

    return models


def _gemini_fallback(settings: AppSettings) -> list[dict]:
    """Return fallback Gemini models when live discovery is unavailable."""
    models: list[dict] = []

    if settings.gemini_default_model:
        default_model = settings.gemini_default_model
        models.append({
            "id": default_model,
            "name": default_model,
            "supported_generation_methods": [],
            "input_token_limit": None,
            "output_token_limit": None,
            "type": "chat",
            "provider": "gemini",
            "source": "fallback-config",
            "available": True,
            "note": "Configured via GEMINI_LLM environment variable.",
        })

    if not models:
        for sample in GEMINI_SAMPLE_MODELS:
            sample_name = sample["name"]
            models.append({
                "id": sample_name,
                "name": sample.get("displayName") or sample_name,
                "supported_generation_methods": sample.get("supportedGenerationMethods", []),
                "input_token_limit": sample.get("inputTokenLimit"),
                "output_token_limit": sample.get("outputTokenLimit"),
                "type": "embedding" if "embed" in sample_name.lower() else "chat",
                "provider": "gemini",
                "source": "sample-data",
                "available": False,
                "note": (
                    "Sample data loaded from user_request.md; supply GOOGLE_API_KEY "
                    "or GEMINI_API_KEY to fetch live models."
                ),
            })

    if not models:
        placeholder = "Add GEMINI_API_KEY to .env"
        models.append({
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
                "Returned from fallback; set GEMINI_API_KEY/GOOGLE_API_KEY to load live models."
            ),
        })

    return models


def _summarize_http_error(exc: Exception) -> str:
    """Produce a short error summary without leaking sensitive headers."""
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code if exc.response else "unknown"
        request_url = str(exc.request.url) if exc.request else "unknown"
        return f"http_status={status}, url={request_url}"
    if isinstance(exc, httpx.RequestError):
        request = getattr(exc, "request", None)
        request_url = str(request.url) if request else "unknown"
        return f"request_error={exc.__class__.__name__}, url={request_url}"
    return exc.__class__.__name__


async def fetch_ollama_models(settings: AppSettings) -> list[dict]:
    if not settings.ollama_base_url:
        logger.info(
            "Ollama base URL not configured; using fallback model data.")
        return _ollama_fallback(settings)

    try:
        async with httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=2),
        ) as client:
            url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
            response = await client.get(url)
            response.raise_for_status()
            models_data = response.json().get("models", [])
    except (httpx.RequestError, httpx.HTTPStatusError) as exc:
        logger.warning(
            "Failed to fetch Ollama models; using fallback data (%s).",
            _summarize_http_error(exc),
        )
        return _ollama_fallback(settings)

    normalized_models = []
    for model in models_data:
        model_name = model.get("name") or model.get("model")
        if not model_name:
            continue
        model_identifier = str(model_name)
        lower_name = model_identifier.lower()
        model_type = "embedding" if (
            "embed" in lower_name or "embedding" in lower_name) else "chat"
        normalized_models.append({
            "id": model.get("digest"),
            "name": str(model_name),
            "size_bytes": model.get("size"),
            "parameter_size": model.get("details", {}).get("parameter_size"),
            "quantization": model.get("details", {}).get("quantization_level"),
            "modified_at": model.get("modified_at"),
            "digest": model.get("digest"),
            "type": model_type,
            "provider": "ollama",
            "source": "ollama",
            "available": True,
        })

    if not normalized_models:
        logger.info(
            "Ollama discovery returned no models; falling back to sample data."
        )
        return _ollama_fallback(settings)

    return normalized_models


async def fetch_gemini_models(
    settings: AppSettings, override_api_key: str | None = None
) -> list[dict]:
    gemini_api_key = override_api_key or settings.gemini_api_key
    if not gemini_api_key:
        logger.info("Gemini API key not provided; using fallback model data.")
        return _gemini_fallback(settings)
    try:
        async with httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=2),
        ) as client:
            url = "https://generativelanguage.googleapis.com/v1/models"
            headers = {"x-goog-api-key": gemini_api_key}
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            models_data = response.json().get("models", [])
    except (httpx.RequestError, httpx.HTTPStatusError) as exc:
        logger.warning(
            "Failed to fetch Gemini models; using fallback data (%s).",
            _summarize_http_error(exc),
        )
        return _gemini_fallback(settings)
    # Normalize and filter data
    normalized_models = []
    for model in models_data:
        raw_methods = model.get("supportedGenerationMethods") or model.get(
            "supported_generation_methods") or []
        supported_methods = [
            str(method) for method in raw_methods if isinstance(method, str)]
        lower_methods = {method.lower() for method in supported_methods}
        display_name = model.get("displayName")
        raw_name = model.get("name")
        combined_label = " ".join(
            part for part in [str(raw_name or ""), str(display_name or "")] if part
        ).strip()
        lower_label = combined_label.lower()
        is_embedding = any(
            "embed" in method for method in lower_methods
        ) or "embed" in lower_label or "embedding" in lower_label

        has_generation_method = any(
            method in lower_methods for method in ("generatecontent", "generatetext")
        )
        if not is_embedding and settings.gemini_require_generate_content and not has_generation_method:
            continue

        normalized_models.append({
            "id": model.get("name"),
            "name": display_name or model.get("name"),
            "supported_generation_methods": supported_methods,
            "input_token_limit": model.get("inputTokenLimit"),
            "output_token_limit": model.get("outputTokenLimit"),
            "type": "embedding" if is_embedding else "chat",
            "provider": "gemini",
            "source": "gemini",
            "available": True,
        })

    if not normalized_models:
        logger.info(
            "Gemini discovery returned no eligible models; falling back to sample data."
        )
        return _gemini_fallback(settings)

    return normalized_models


def compute_available_providers(
    settings: AppSettings, override_gemini_api_key: str | None
) -> list[str]:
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


class ChatHistoryEntry(BaseModel):
    role: Literal["user", "assistant"]
    content: str = ""


class AssistantChatPayload(BaseModel):
    message: str
    history: list[ChatHistoryEntry] = []
    llm_provider: Literal["ollama", "gemini"] | None = None
    llm_model: str | None = None
    tool: Literal["auto", "rag_search",
                  "flashcard_designer", "none"] | None = None


class IndexFilesRequest(BaseModel):
    file_ids: List[str] = Field(default_factory=list, alias="file_ids")


FILE_METADATA_LOCK = asyncio.Lock()


def _resolve_storage_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if not path.is_absolute():
        return (PROJECT_ROOT / path).resolve()
    return path


def _get_upload_directory(settings: AppSettings) -> Path:
    directory = _resolve_storage_path(settings.upload_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _get_metadata_path(settings: AppSettings) -> Path:
    directory = _get_upload_directory(settings)
    return directory / "metadata.json"


def _load_metadata(metadata_path: Path) -> Dict[str, Dict[str, object]]:
    if not metadata_path.exists():
        return {}
    try:
        with metadata_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse metadata at %s: %s", metadata_path, exc)
        return {}
    if not isinstance(data, dict):
        logger.warning(
            "Unexpected metadata format at %s. Resetting.", metadata_path)
        return {}
    filtered: Dict[str, Dict[str, object]] = {}
    for key, value in data.items():
        if isinstance(key, str) and isinstance(value, dict):
            filtered[key] = value
    return filtered


def _save_metadata(metadata_path: Path, metadata: Dict[str, Dict[str, object]]) -> None:
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    with metadata_path.open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)


def _read_text_from_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".csv", ".json"}:
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read text file %s: %s", path.name, exc)
            return ""

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except Exception as exc:  # noqa: BLE001
            logger.warning("pypdf is unavailable: %s", exc)
            return ""
        try:
            reader = PdfReader(path)
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Failed to extract PDF text from %s: %s", path.name, exc)
            return ""

    if suffix in {".docx"}:
        try:
            import docx2txt  # type: ignore
        except Exception as exc:  # noqa: BLE001
            logger.warning("docx2txt is unavailable: %s", exc)
            return ""
        try:
            return docx2txt.process(str(path)) or ""
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Failed to extract DOCX text from %s: %s", path.name, exc)
            return ""

    if suffix in {".html", ".htm"}:
        try:
            from bs4 import BeautifulSoup  # type: ignore
        except Exception:
            BeautifulSoup = None  # type: ignore
        if BeautifulSoup:
            try:
                html = path.read_text(encoding="utf-8", errors="ignore")
                soup = BeautifulSoup(html, "html.parser")
                return soup.get_text(separator="\n")
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Failed to extract HTML text from %s: %s", path.name, exc)
                return ""

    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def _chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    chunk_size = max(chunk_size, 1)
    overlap = max(min(chunk_overlap, chunk_size - 1), 0)
    step = chunk_size - overlap
    chunks: List[str] = []
    start = 0
    while start < len(cleaned):
        end = start + chunk_size
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += step
    return chunks


def _build_langchain_messages(
    history: list[ChatHistoryEntry],
    latest_message: str,
    system_prompt: str | None = None,
) -> list[BaseMessage]:
    messages: list[BaseMessage] = []

    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))

    for entry in history:
        content = entry.content.strip()
        if not content:
            continue
        if entry.role == "assistant":
            messages.append(AIMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))

    final_content = latest_message.strip()
    if final_content:
        messages.append(HumanMessage(content=final_content))

    return messages


async def chat_with_ollama(settings: AppSettings, model: str, payload: AssistantChatPayload) -> str:
    if not settings.ollama_base_url:
        raise HTTPException(
            status_code=400, detail="Ollama base URL is not configured.")

    base_url = settings.ollama_base_url.rstrip("/")
    messages = _build_langchain_messages(payload.history, payload.message)

    chat_kwargs: dict[str, object] = {"base_url": base_url, "model": model}
    keep_alive = settings.ollama_keep_alive
    if keep_alive:
        chat_kwargs["keep_alive"] = keep_alive
    chat = ChatOllama(**chat_kwargs)

    try:
        response = await asyncio.to_thread(chat.invoke, messages)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Failed to generate Ollama response via LangChain: %s", exc)
        raise HTTPException(
            status_code=502, detail="Failed to generate response with Ollama.") from exc

    if isinstance(response, BaseMessage):
        content = getattr(response, "content", "")
        if isinstance(content, str) and content.strip():
            return content

    if isinstance(response, str) and response.strip():
        return response

    raise HTTPException(status_code=502, detail="Ollama response was empty.")


async def chat_with_gemini(settings: AppSettings, model: str, payload: AssistantChatPayload, api_key_override: str | None) -> str:
    api_key = api_key_override or settings.gemini_api_key
    if not api_key:
        raise HTTPException(
            status_code=400, detail="Gemini API key is not configured.")

    messages = _build_langchain_messages(payload.history, payload.message)
    normalized_model = model.split("/")[-1].strip()
    chat = ChatGoogleGenerativeAI(
        model=normalized_model, google_api_key=api_key)

    try:
        response = await asyncio.to_thread(chat.invoke, messages)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Failed to generate Gemini response via LangChain: %s", exc)
        raise HTTPException(
            status_code=502, detail="Failed to generate response with Gemini.") from exc

    if isinstance(response, BaseMessage):
        content = getattr(response, "content", "")
        if isinstance(content, str) and content.strip():
            return content

    if isinstance(response, str) and response.strip():
        return response

    raise HTTPException(status_code=502, detail="Gemini response was empty.")


def resolve_provider_and_model(
    payload: AssistantChatPayload, settings: AppSettings, api_key_override: str | None
) -> tuple[str, str]:
    provider = payload.llm_provider or settings.primary_llm_provider
    if provider not in {"ollama", "gemini"}:
        raise HTTPException(
            status_code=400, detail=f"Unsupported provider '{provider}'.")

    if provider == "ollama":
        model = payload.llm_model or settings.ollama_default_model
        if not model:
            raise HTTPException(
                status_code=400, detail="No Ollama model configured. Please select one in settings.")
        return provider, model

    model = payload.llm_model or settings.gemini_default_model
    if not model:
        raise HTTPException(
            status_code=400, detail="No Gemini model configured. Please select one in settings.")
    if not (api_key_override or settings.gemini_api_key):
        raise HTTPException(
            status_code=400, detail="Gemini API key is required to use Gemini provider.")
    return provider, model


# --- FastAPI App ---
app = FastAPI(
    title="AI Model Discovery Service",
    description="Provides a unified API to discover available models from various AI providers.",
    version="1.0.0",
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    # Allow all for local dev, can be restricted in production
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- API Endpoints ---


@app.get("/health", tags=["Service Health"])
async def health_check() -> dict[str, bool]:
    return {"ok": True}


@app.get("/providers", tags=["Providers"])
async def get_providers(
    x_gemini_api_key: str | None = Header(
        default=None, alias="X-Gemini-Api-Key")
) -> list[str]:
    settings = get_settings()
    return compute_available_providers(settings, x_gemini_api_key)


@app.get("/models/ollama", tags=["Models"])
async def get_ollama_models_endpoint() -> list[dict]:
    return await fetch_ollama_models(get_settings())


@app.get("/models/gemini", tags=["Models"])
async def get_gemini_models_endpoint(
    x_gemini_api_key: str | None = Header(
        default=None, alias="X-Gemini-Api-Key")
) -> list[dict]:
    settings = get_settings()
    return await fetch_gemini_models(settings, x_gemini_api_key)


@app.get("/models", tags=["Models"])
async def get_all_models(
    x_gemini_api_key: str | None = Header(
        default=None, alias="X-Gemini-Api-Key")
) -> dict[str, list[dict]]:
    settings = get_settings()
    providers = compute_available_providers(settings, x_gemini_api_key)

    tasks = []
    provider_order: list[str] = []

    if "ollama" in providers:
        tasks.append(fetch_ollama_models(settings))
        provider_order.append("ollama")
    if "gemini" in providers:
        tasks.append(fetch_gemini_models(settings, x_gemini_api_key))
        provider_order.append("gemini")

    results = await asyncio.gather(*tasks) if tasks else []

    response = {"providers": []}
    for provider, models in zip(provider_order, results):
        response["providers"].append({"provider": provider, "models": models})

    return response


@app.post("/chat/assistant", tags=["Chat"])
async def chat_assistant(
    payload: AssistantChatPayload,
    x_gemini_api_key: str | None = Header(
        default=None, alias="X-Gemini-Api-Key"),
) -> dict[str, object]:
    settings = get_settings()
    provider, model = resolve_provider_and_model(
        payload, settings, x_gemini_api_key)

    if provider == "ollama":
        answer = await chat_with_ollama(settings, model, payload)
    else:
        answer = await chat_with_gemini(settings, model, payload, x_gemini_api_key)

    return {
        "answer": answer,
        "citations": [],
        "used_tools": [],
        "flashcards": [],
    }


def _sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "upload"
    name = Path(filename).name
    return name or "upload"


async def _write_upload_file(destination: Path, upload: UploadFile, max_bytes: int) -> int:
    size = 0
    try:
        with destination.open("wb") as buffer:
            while True:
                chunk = await upload.read(1 << 20)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum size of {max_bytes // (1024 * 1024)} MB.",
                    )
                buffer.write(chunk)
    except HTTPException:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to write uploaded file %s: %s",
                     destination.name, exc)
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500, detail="Failed to store uploaded file.") from exc
    finally:
        await upload.close()
    return size


@app.post("/files/upload", tags=["Files"])
async def upload_file_endpoint(file: UploadFile = File(...)) -> dict[str, object]:
    settings = get_settings()
    storage_dir = _get_upload_directory(settings)
    metadata_path = _get_metadata_path(settings)

    file_id = uuid.uuid4().hex
    original_name = _sanitize_filename(file.filename)
    stored_filename = f"{file_id}{Path(original_name).suffix}"
    destination = storage_dir / stored_filename

    max_bytes = settings.max_file_size_mb * 1024 * 1024
    content_type = file.content_type
    size = await _write_upload_file(destination, file, max_bytes)

    now = datetime.now(timezone.utc).isoformat()
    record = {
        "id": file_id,
        "original_filename": original_name,
        "stored_filename": stored_filename,
        "size": size,
        "indexed": False,
        "chunk_count": 0,
        "created_at": now,
        "updated_at": now,
        "content_type": content_type,
    }

    async with FILE_METADATA_LOCK:
        metadata = _load_metadata(metadata_path)
        metadata[file_id] = record
        _save_metadata(metadata_path, metadata)

    return {
        "fileId": file_id,
        "filename": original_name,
        "size": size,
        "contentType": content_type,
    }


@app.get("/files", tags=["Files"])
async def list_files_endpoint() -> list[dict[str, object]]:
    settings = get_settings()
    metadata_path = _get_metadata_path(settings)
    async with FILE_METADATA_LOCK:
        metadata = _load_metadata(metadata_path)
    records = list(metadata.values())
    records.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return records


@app.get("/files/{file_id}/download", tags=["Files"])
async def download_file_endpoint(file_id: str) -> FileResponse:
    settings = get_settings()
    metadata_path = _get_metadata_path(settings)
    storage_dir = _get_upload_directory(settings)

    async with FILE_METADATA_LOCK:
        metadata = _load_metadata(metadata_path)
        entry = metadata.get(file_id)

    if entry is None:
        raise HTTPException(status_code=404, detail="File not found.")

    stored_filename = str(entry.get("stored_filename") or "")
    if not stored_filename:
        raise HTTPException(
            status_code=404, detail="File has no stored content.")

    file_path = storage_dir / stored_filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file is missing.")

    media_type = entry.get("content_type") or "application/octet-stream"
    original_name = str(entry.get("original_filename") or stored_filename)

    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=original_name,
    )


@app.delete("/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Files"])
async def delete_file_endpoint(file_id: str) -> Response:
    settings = get_settings()
    metadata_path = _get_metadata_path(settings)
    storage_dir = _get_upload_directory(settings)

    async with FILE_METADATA_LOCK:
        metadata = _load_metadata(metadata_path)
        record = metadata.pop(file_id, None)
        if record is None:
            raise HTTPException(status_code=404, detail="File not found.")
        _save_metadata(metadata_path, metadata)

    stored_filename = str(record.get("stored_filename") or "")
    if stored_filename:
        try:
            (storage_dir / stored_filename).unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to remove file %s: %s",
                           stored_filename, exc)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/rag/index", tags=["RAG"])
async def index_files_endpoint(payload: IndexFilesRequest) -> dict[str, object]:
    settings = get_settings()
    metadata_path = _get_metadata_path(settings)
    storage_dir = _get_upload_directory(settings)
    unique_ids: List[str] = list(dict.fromkeys(payload.file_ids))

    total_chunks = 0
    files_indexed = 0
    skipped: List[str] = []
    now = datetime.now(timezone.utc).isoformat()

    async with FILE_METADATA_LOCK:
        metadata = _load_metadata(metadata_path)
        for file_id in unique_ids:
            entry = metadata.get(file_id)
            if entry is None:
                skipped.append(file_id)
                continue
            stored_name = str(entry.get("stored_filename") or "")
            file_path = storage_dir / stored_name if stored_name else None
            chunk_count = 0
            if file_path and file_path.exists():
                text = _read_text_from_file(file_path)
                chunks = _chunk_text(
                    text, settings.chunk_size, settings.chunk_overlap)
                chunk_count = len(chunks)
            else:
                skipped.append(file_id)
                entry["chunk_count"] = 0
                entry["indexed"] = False
                entry["updated_at"] = now
                continue

            if chunk_count == 0:
                skipped.append(file_id)
                entry["chunk_count"] = 0
                entry["indexed"] = False
                entry["updated_at"] = now
                continue

            entry["chunk_count"] = chunk_count
            entry["indexed"] = True
            entry["updated_at"] = now
            files_indexed += 1
            total_chunks += chunk_count
        _save_metadata(metadata_path, metadata)

    return {"indexed": total_chunks, "files_indexed": files_indexed, "skipped": skipped}

# --- README Snippet ---
README_SNIPPET = """
## Running the Service

1.  **Install dependencies:**

    ```bash
    pip install "fastapi[all]" pydantic-settings httpx
    ```

2.  **Configure your environment:**

    Create a `.env` file in the `backend` directory by copying the `.env.example` file:

    ```bash
    cp .env.example .env
    ```

    Edit the `.env` file to add your `GEMINI_API_KEY` if you have one.

3.  **Run the server:**

    ```bash
    uvicorn app:app --reload --app-dir backend
    ```

    The service will be available at `http://127.0.0.1:8000`.
"""


@app.get("/readme", tags=["Documentation"], response_class=httpx.Response)
async def get_readme() -> str:
    return README_SNIPPET
