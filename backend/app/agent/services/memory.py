"""Conversation memory as a pgvector collection, so history is recalled by relevance
instead of replayed wholesale.

Each user/assistant message is embedded (Jina) and stored as one Document scoped to its
conversation. At turn time we retrieve the top-k messages relevant to the new user message
(excluding the recent ones already included verbatim). Mirrors the CV/job stores in
`app/cv/services/vectorstore.py` and `app/jobs/services/vectorstore.py`.
"""

from functools import lru_cache

from langchain_core.documents import Document
from langchain_postgres import PGVector

from app.core.database import engine
from app.core.llm import get_embeddings

COLLECTION_NAME = "chat_messages"


@lru_cache
def get_chat_store() -> PGVector:
    return PGVector(
        embeddings=get_embeddings(),
        collection_name=COLLECTION_NAME,
        connection=engine,  # reuse the app engine (prepared statements disabled for PgBouncer)
        use_jsonb=True,
    )


def index_message(
    message_id: str, conversation_id: str, user_id: str, role: str, content: str
) -> None:
    """Embed and store one message. Best-effort — callers wrap this in try/except so a
    failed embed never breaks the chat turn (matches the CV route's tolerant indexing)."""
    text = (content or "").strip()
    if not text:
        return
    store = get_chat_store()
    store.delete(ids=[message_id])
    store.add_documents(
        [Document(
            page_content=text,
            metadata={
                "message_id": message_id,
                "conversation_id": conversation_id,
                "user_id": user_id,
                "role": role,
            },
        )],
        ids=[message_id],
    )


def retrieve_relevant(
    conversation_id: str, query: str, k: int, exclude_ids: list[str]
) -> list[Document]:
    """Top-k older messages in this conversation relevant to `query`, skipping the recent
    messages already included verbatim (`exclude_ids`)."""
    if not query.strip():
        return []
    flt: dict = {"conversation_id": {"$eq": conversation_id}}
    if exclude_ids:
        flt["message_id"] = {"$nin": exclude_ids}
    return get_chat_store().similarity_search(query, k=k, filter=flt)
