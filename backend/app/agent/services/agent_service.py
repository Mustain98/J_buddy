"""The agent turn: build context, run a bounded tool-calling loop over ChatGroq, persist,
and return the reply plus any job cards / structured artifact.
"""

from arq.connections import ArqRedis
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from sqlmodel import Session

from app.agent.models.conversation import Conversation, ROLE_ASSISTANT, ROLE_USER
from app.agent.schemas.agent_schema import ChatResponse
from app.agent.services import conversation_service as convo_svc
from app.agent.services.context import build_system_prompt
from app.agent.services.tools import TOOL_SCHEMAS, ToolContext, dispatch
from app.core.llm import get_agent_chat

MAX_ITERS = 5


def _text(content) -> str:
    """LangChain message content can be a string or a list of parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p if isinstance(p, str) else str(p.get("text", "")) for p in content)
    return str(content or "")


async def run_agent(
    session: Session,
    user_id: str,
    conversation: Conversation,
    user_message: str,
    arq: ArqRedis,
) -> ChatResponse:
    system = build_system_prompt(session, user_id, conversation.job_id)

    # Prior context (before we persist the new user turn), then persist the user message.
    history = await convo_svc.assemble_history_for_llm(session, conversation.id, user_message)
    await convo_svc.append_message(session, conversation.id, ROLE_USER, user_message)

    messages: list = [SystemMessage(content=system), *history, HumanMessage(content=user_message)]

    ctx = ToolContext(
        session=session,
        user_id=user_id,
        arq=arq,
        job_id=conversation.job_id,
        conversation_id=conversation.id,
        latest_artifact=lambda t: convo_svc.latest_artifact(session, conversation.id, t),
    )
    model_without_tools = get_agent_chat()
    model_with_tools = model_without_tools.bind_tools(TOOL_SCHEMAS)
    has_artifact = False

    jobs_by_id: dict[str, dict] = {}
    artifact: dict | None = None
    ai: AIMessage | None = None

    for _ in range(MAX_ITERS):
        current_model = model_without_tools if has_artifact else model_with_tools
        ai = await current_model.ainvoke(messages)
        messages.append(ai)
        tool_calls = getattr(ai, "tool_calls", None) or []
        if not tool_calls:
            break
        for tc in tool_calls:
            result = await dispatch(tc["name"], tc.get("args") or {}, ctx)
            for card in result.jobs:
                jobs_by_id[card["id"]] = card
            if result.artifact is not None:
                artifact = result.artifact
                has_artifact = True
            messages.append(ToolMessage(content=result.content, tool_call_id=tc["id"]))

    reply = _text(ai.content) if ai is not None else ""
    tool_calls_log = getattr(ai, "tool_calls", None) if ai is not None else None

    await convo_svc.append_message(
        session, conversation.id, ROLE_ASSISTANT, reply,
        tool_calls=tool_calls_log or None, artifact=artifact,
    )

    return ChatResponse(
        conversation_id=conversation.id,
        reply=reply,
        jobs=list(jobs_by_id.values()),
        artifact=artifact,
    )
