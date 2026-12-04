"""FastAPI backend for the in-app AI Product Copilot.

Exposes a non-streaming REST endpoint, a history endpoint (multi-turn
memory introspection), and a WebSocket endpoint that streams each step of
the agent's run as it happens.
"""
from __future__ import annotations

import json

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.agent import get_history, run_turn, stream_turn
from app.schemas import ChatRequest, ChatResponse, HistoryResponse

app = FastAPI(
    title="AI Product Copilot",
    version="0.1.0",
    description=(
        "In-app AI Copilot for SaaS teams: multi-turn memory, structured "
        "function-calling, and streaming responses over WebSockets."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    reply = run_turn(request.session_id, request.message)
    return ChatResponse(session_id=request.session_id, reply=reply)


@app.get("/sessions/{session_id}/history", response_model=HistoryResponse)
def history(session_id: str) -> HistoryResponse:
    return HistoryResponse(session_id=session_id, history=get_history(session_id))


@app.websocket("/ws/chat/{session_id}")
async def ws_chat(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                payload = json.loads(raw)
                message = payload["message"]
            except (json.JSONDecodeError, KeyError, TypeError):
                await websocket.send_text(json.dumps({"error": "expected {\"message\": str}"}))
                continue

            async for chunk in stream_turn(session_id, message):
                await websocket.send_text(json.dumps({"type": "step", **chunk}))

            await websocket.send_text(json.dumps({"type": "done"}))
    except WebSocketDisconnect:
        pass
