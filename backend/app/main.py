"""FastAPI application entry point"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db import init_db
from app.llm.factory import (
    compute_available_providers,
    fetch_gemini_models,
    fetch_ollama_models,
)
from app.routers import chat, files, flashcards, rag, todo


def create_app() -> FastAPI:
    """Create and configure the FastAPI application"""

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        """FastAPI lifespan manager (replaces deprecated startup event)."""
        init_db()
        yield

    app = FastAPI(
        title="AI Flashcard Study Assistant",
        description="RAG-grounded flashcard generation and study system",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(chat.router)
    app.include_router(files.router)
    app.include_router(flashcards.router)
    app.include_router(rag.router)
    app.include_router(todo.router)

    # Health check
    @app.get("/health", tags=["Health"])
    async def health_check() -> dict:
        """Health check endpoint"""
        return {"ok": True}

    # Provider endpoints
    @app.get("/providers", tags=["Providers"])
    async def get_providers(
        x_gemini_api_key: str | None = None,
    ) -> list[str]:
        """Get available LLM providers"""
        settings = get_settings()
        return compute_available_providers(settings, x_gemini_api_key)

    # Model endpoints
    @app.get("/models/ollama", tags=["Models"])
    async def get_ollama_models() -> list[dict]:
        """Get available Ollama models"""
        settings = get_settings()
        return await fetch_ollama_models(settings)

    @app.get("/models/gemini", tags=["Models"])
    async def get_gemini_models(
        x_gemini_api_key: str | None = None,
    ) -> list[dict]:
        """Get available Gemini models"""
        settings = get_settings()
        return await fetch_gemini_models(settings, x_gemini_api_key)

    @app.get("/models", tags=["Models"])
    async def get_all_models(
        x_gemini_api_key: str | None = None,
    ) -> dict:
        """Get all available models from all providers"""
        settings = get_settings()
        providers = compute_available_providers(settings, x_gemini_api_key)

        tasks = []
        provider_order = []

        if "ollama" in providers:
            tasks.append(fetch_ollama_models(settings))
            provider_order.append("ollama")

        if "gemini" in providers:
            tasks.append(fetch_gemini_models(settings, x_gemini_api_key))
            provider_order.append("gemini")

        import asyncio

        results = await asyncio.gather(*tasks) if tasks else []

        response = {"providers": []}
        for provider, models in zip(provider_order, results):
            response["providers"].append(
                {"provider": provider, "models": models})

        return response

    return app


# Create app instance
app = create_app()
