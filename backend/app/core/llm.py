"""LangChain client factories: Groq chat + Jina (task-aware) embeddings.

Both are built from `settings` so the rest of the app never touches provider SDKs
directly. Groq supplies the chat model; Jina supplies embeddings.

`jina-embeddings-v3` is task-tuned: documents are embedded with the
`retrieval.passage` task and queries with `retrieval.query`. The two are trained
to align, which gives noticeably better retrieval than a single generic task —
so we call the Jina API directly rather than use the (task-less, deprecated)
community wrapper.
"""

from functools import lru_cache
from typing import List

import httpx
from langchain_core.embeddings import Embeddings
from langchain_core.runnables import Runnable
from langchain_groq import ChatGroq

from app.core.config import settings

JINA_API_URL = "https://api.jina.ai/v1/embeddings"


class JinaEmbeddings(Embeddings):
    """Jina embeddings with per-call task selection (passage vs query)."""

    def __init__(self, api_key: str, model: str):
        self._api_key = api_key
        self._model = model

    def _embed(self, texts: List[str], task: str) -> List[List[float]]:
        resp = httpx.post(
            JINA_API_URL,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self._model, "task": task, "input": texts},
            timeout=60.0,
        )
        resp.raise_for_status()
        data = sorted(resp.json()["data"], key=lambda d: d["index"])
        return [d["embedding"] for d in data]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._embed(texts, "retrieval.passage")

    def embed_query(self, text: str) -> List[float]:
        return self._embed([text], "retrieval.query")[0]


@lru_cache
def get_chat() -> ChatGroq:
    return ChatGroq(
        api_key=settings.LLM_API_KEY,
        model=settings.LLM_MODEL,
        temperature=0,
    )


@lru_cache
def get_agent_chat() -> Runnable:
    """Conversational model for the job agent. Kept separate from ``get_chat`` (which is
    temperature-0 for deterministic structured output) — the chat agent wants some
    variation and must be a tool-calling-capable Groq model. Falls back to LLM_MODEL."""
    main_model = ChatGroq(
        api_key=settings.LLM_API_KEY,
        model=settings.AGENT_MODEL or settings.LLM_MODEL,
        temperature=0.4,
    )
    
    fallback_model_name = settings.FALLBACK_MODEL or "openai/gpt-oss-120b"
    fallback_model = ChatGroq(
        api_key=settings.LLM_API_KEY,
        model=fallback_model_name,
        temperature=0.4,
    )
    
    return main_model.with_fallbacks([fallback_model])


@lru_cache
def get_embeddings() -> JinaEmbeddings:
    return JinaEmbeddings(
        api_key=settings.EMBEDDING_API_KEY,
        model=settings.EMBEDDING_MODEL,
    )
