"""Conversation persistence + assembling the model's context each turn.

History is NOT replayed wholesale: the model sees the last few messages verbatim plus the
handful of older messages most relevant to the new user message (retrieved from the
`chat_messages` vector store). User/assistant messages are indexed on write.
"""

import asyncio

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlmodel import Session, col, desc, select

from app.agent.models.conversation import (
    Conversation,
    Message,
    ROLE_ASSISTANT,
    ROLE_USER,
    utcnow,
)
from app.agent.services import memory
from app.jobs.models.job import Job

RECENT_TURNS = 6   # most recent messages included verbatim
RELEVANT_K = 4     # older messages pulled in by relevance


def get_or_create_conversation(
    session: Session,
    user_id: str,
    conversation_id: str | None,
    job_id: str | None,
    first_message: str,
    new_conversation: bool = False,
) -> Conversation:
    """Resolve the thread a message belongs to — the client never has to manage ids.

    Order: a provided-and-owned conversation_id wins; otherwise (omitted, blank, unknown,
    or someone else's) continue the user's most recent conversation; create one (system
    uuid) only when there is nothing to continue or ``new_conversation`` is set. Never 404s.
    An unknown job_id is ignored rather than raising an FK error.
    """
    # Validate the job focus up front — a bogus id must not become an FK violation.
    if job_id and session.get(Job, job_id) is None:
        job_id = None
    if job_id:
        # Selecting a job for the thread is a commitment — auto-save it to the kanban
        # board (no-op if already there). Best-effort: never break the chat turn.
        try:
            from app.board import service as board_service
            board_service.ensure_saved(session, user_id, job_id)
        except Exception:
            pass

    convo: Conversation | None = None
    if conversation_id and conversation_id.strip():
        convo = session.get(Conversation, conversation_id.strip())
        if convo is not None and convo.user_id != user_id:
            convo = None  # someone else's thread — fall through, don't leak
    if convo is None and not new_conversation:
        # Continue where the user left off.
        convo = session.exec(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(desc(Conversation.updated_at))
        ).first()

    if convo is not None:
        # Let the user re-focus the thread on a newly selected job.
        if job_id and convo.job_id != job_id:
            convo.job_id = job_id
            convo.updated_at = utcnow()
            session.add(convo)
            session.commit()
            session.refresh(convo)
        return convo

    convo = Conversation(
        user_id=user_id,
        job_id=job_id,
        title=(first_message.strip()[:60] or "New chat"),
    )
    session.add(convo)
    session.commit()
    session.refresh(convo)
    return convo


async def append_message(
    session: Session,
    conversation_id: str,
    role: str,
    content: str,
    tool_calls: list | None = None,
    artifact: dict | None = None,
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        role=role,
        content=content or "",
        tool_calls=tool_calls,
        artifact=artifact,
    )
    session.add(msg)
    # Touch the conversation so listings sort by activity.
    convo = session.get(Conversation, conversation_id)
    if convo:
        convo.updated_at = utcnow()
        session.add(convo)
    session.commit()
    session.refresh(msg)

    # Index user/assistant text for RAG recall — best-effort, never break the turn.
    if role in (ROLE_USER, ROLE_ASSISTANT) and (content or "").strip():
        try:
            await asyncio.to_thread(
                memory.index_message, msg.id, conversation_id, convo.user_id if convo else "",
                role, content,
            )
        except Exception:
            pass
    return msg


def latest_artifact(session: Session, conversation_id: str, type_str: str) -> dict | None:
    """Most recent stored artifact of a given type in this conversation (for revisions)."""
    rows = session.exec(
        select(Message)
        .where(Message.conversation_id == conversation_id, col(Message.artifact).is_not(None))
        .order_by(desc(Message.created_at))
    ).all()
    for m in rows:
        if isinstance(m.artifact, dict) and m.artifact.get("type") == type_str:
            return m.artifact
    return None


async def assemble_history_for_llm(
    session: Session, conversation_id: str, user_message: str
) -> list[BaseMessage]:
    """Recent messages verbatim + older messages retrieved by relevance, in chronological
    order, mapped to LangChain messages."""
    # Most recent user/assistant messages (newest first, then reversed to chronological).
    recent = session.exec(
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            col(Message.role).in_([ROLE_USER, ROLE_ASSISTANT]),
        )
        .order_by(desc(Message.created_at))
        .limit(RECENT_TURNS)
    ).all()
    recent = list(reversed(recent))
    recent_ids = {m.id for m in recent}

    # Older messages relevant to the new question (skip ones already in `recent`).
    docs = await asyncio.to_thread(
        memory.retrieve_relevant, conversation_id, user_message, RELEVANT_K, list(recent_ids)
    )
    retrieved_ids = [
        d.metadata.get("message_id")
        for d in docs
        if d.metadata.get("message_id") and d.metadata.get("message_id") not in recent_ids
    ]
    retrieved: list[Message] = []
    if retrieved_ids:
        retrieved = session.exec(
            select(Message).where(col(Message.id).in_(retrieved_ids))
        ).all()

    combined = {m.id: m for m in (*retrieved, *recent)}
    ordered = sorted(combined.values(), key=lambda m: m.created_at)

    out: list[BaseMessage] = []
    for m in ordered:
        content = m.content or ""
        if m.id not in recent_ids:
            content = "[earlier in conversation] " + content
        out.append(HumanMessage(content=content) if m.role == ROLE_USER else AIMessage(content=content))
    return out
