"""Builds the LangGraph Copilot agent: a ReAct agent with structured
function-calling tools and per-session multi-turn memory.

Model selection: uses ChatGroq when GROQ_API_KEY is set (free tier, fast),
ChatOpenAI when OPENAI_API_KEY is set, and otherwise falls back to a
deterministic offline model so the graph can be built, run and
unit-tested without any network access.
"""
from __future__ import annotations

import asyncio
import os
import threading
from typing import AsyncIterator

from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from app.tools import ALL_TOOLS

SYSTEM_PROMPT = (
    "You are an in-app product copilot for a SaaS billing/ops platform. "
    "Use the available tools to look up account plans, invoices, and docs, "
    "or to file a support ticket, whenever the user's question calls for "
    "one. Remember earlier turns in the conversation. Keep answers short "
    "and concrete."
)

# A single process-wide checkpointer gives every session (keyed by
# thread_id) its own persisted message history, which is what makes the
# Copilot's "multi-turn memory" work: the same session_id can be called
# repeatedly and the agent will recall earlier turns.
_checkpointer = MemorySaver()

def _make_offline_demo_model():
    """A minimal stand-in chat model used when no API key is set.

    It's a real `BaseChatModel` (so it works with `create_react_agent`), but
    never makes a network call: it always answers directly rather than
    calling a tool, so the ReAct loop terminates immediately with a canned
    reply. Swap this out by setting GROQ_API_KEY or OPENAI_API_KEY.
    """
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult

    class OfflineDemoChatModel(BaseChatModel):
        def bind_tools(self, _tools, **_kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **_kwargs) -> ChatResult:
            last_user = next(
                (m.content for m in reversed(messages) if m.type == "human"), ""
            )
            reply = (
                "(offline demo mode) I heard: "
                f"\"{last_user}\". Set GROQ_API_KEY or OPENAI_API_KEY for a "
                "real, tool-using Copilot reply."
            )
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])

        @property
        def _llm_type(self) -> str:
            return "offline-demo"

    return OfflineDemoChatModel()

def _build_model():
    if os.getenv("GROQ_API_KEY"):
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), temperature=0
        )
    if os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    return _make_offline_demo_model()

def build_agent():
    """Compile and return the LangGraph Copilot agent graph."""
    model = _build_model()
    return create_react_agent(
        model, tools=ALL_TOOLS, state_modifier=SYSTEM_PROMPT, checkpointer=_checkpointer
    )

_agent = None

def get_agent():
    global _agent
    if _agent is None:
        _agent = build_agent()
    return _agent

def run_turn(session_id: str, message: str) -> str:
    """Run one turn of the conversation for the given session and return the
    agent's final text reply. Earlier turns in the same session are
    automatically recalled via the checkpointer."""
    agent = get_agent()
    config = {"configurable": {"thread_id": session_id}}
    result = agent.invoke({"messages": [("user", message)]}, config=config)
    final_message = result["messages"][-1]
    return getattr(final_message, "content", str(final_message))

async def stream_turn(session_id: str, message: str) -> AsyncIterator[dict]:
    """Stream the agent's run for one turn, yielding a small dict for every
    new message the graph produces (tool calls, tool results, and finally
    the AI's reply) as soon as each is available.

    This is real step-by-step LangGraph streaming (`stream_mode="values"`),
    not just the final answer chopped into pieces: a client watching the
    WebSocket sees the Copilot's tool calls land before its final answer,
    which is what makes the UI feel near-zero-latency even though the whole
    turn may take a second or two end to end.
    """
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_event_loop()

    def producer() -> None:
        try:
            agent = get_agent()
            config = {"configurable": {"thread_id": session_id}}
            seen = 0
            for step in agent.stream(
                {"messages": [("user", message)]}, config=config, stream_mode="values"
            ):
                messages = step.get("messages", [])
                for msg in messages[seen:]:
                    role = getattr(msg, "type", "unknown")
                    content = getattr(msg, "content", "")
                    tool_calls = getattr(msg, "tool_calls", None) or []
                    chunk = {
                        "role": role,
                        "content": content,
                        "tool_calls": [tc.get("name") for tc in tool_calls],
                    }
                    loop.call_soon_threadsafe(queue.put_nowait, chunk)
                seen = len(messages)
        except Exception as exc:  # noqa: BLE001 - surface to the client
            loop.call_soon_threadsafe(queue.put_nowait, {"error": str(exc)})
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    threading.Thread(target=producer, daemon=True).start()

    while True:
        item = await queue.get()
        if item is None:
            break
        yield item

def get_history(session_id: str) -> list[dict]:
    """Return the stored conversation history for a session, oldest first."""
    agent = get_agent()
    config = {"configurable": {"thread_id": session_id}}
    state = agent.get_state(config)
    if not state or not state.values:
        return []
    messages = state.values.get("messages", [])
    history = []
    for message in messages:
        role = getattr(message, "type", "unknown")
        content = getattr(message, "content", "")
        if content:
            history.append({"role": role, "content": content})
    return history
