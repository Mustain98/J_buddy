"""Job agent chat endpoints."""

from arq.connections import ArqRedis
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, desc, select

from app.agent.models.conversation import Conversation, Message
from app.agent.schemas.agent_schema import (
    ChatRequest,
    ChatResponse,
    ConversationRead,
    MessageRead,
)
from app.agent.services.agent_service import run_agent
from app.agent.services.conversation_service import get_or_create_conversation
from app.core.database import get_session
from app.task_manager.deps import get_arq
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    if not body.message.strip():
        raise HTTPException(status_code=422, detail="Message cannot be empty")
    user_id = str(current_user.id)

    conversation = get_or_create_conversation(
        session, user_id, body.conversation_id, body.job_id, body.message,
        new_conversation=body.new_conversation,
    )
    return await run_agent(session, user_id, conversation, body.message, arq)


@router.get("/conversations", response_model=list[ConversationRead])
async def list_conversations(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    user_id = str(current_user.id)
    return session.exec(
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(desc(Conversation.updated_at))
    ).all()


@router.get("/conversations/{conversation_id}", response_model=list[MessageRead])
async def get_conversation(
    conversation_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    convo = session.get(Conversation, conversation_id)
    if convo is None or convo.user_id != str(current_user.id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return session.exec(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    ).all()
