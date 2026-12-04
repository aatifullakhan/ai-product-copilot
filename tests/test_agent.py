import pytest

from app.agent import get_history, run_turn


def test_run_turn_returns_string_reply():
    reply = run_turn("test-session-1", "hello there")
    assert isinstance(reply, str)
    assert len(reply) > 0


def test_multi_turn_memory_persists_across_calls():
    session = "test-session-memory"
    run_turn(session, "my favorite color is teal")
    run_turn(session, "what did I just tell you?")

    history = get_history(session)
    # Both user turns and both AI replies should be present in order.
    roles = [h["role"] for h in history]
    assert roles.count("human") == 2
    assert roles.count("ai") == 2
    assert "teal" in history[0]["content"]


def test_history_is_empty_for_new_session():
    assert get_history("brand-new-session-xyz") == []


@pytest.mark.asyncio
async def test_stream_turn_yields_at_least_one_step():
    from app.agent import stream_turn

    chunks = []
    async for chunk in stream_turn("test-session-stream", "hello"):
        chunks.append(chunk)
    assert len(chunks) >= 1
    assert chunks[-1]["role"] == "ai"
