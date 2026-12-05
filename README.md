# AI Product Copilot — In-App LLM Assistant for SaaS Teams

An in-app AI Copilot with multi-turn memory and structured function-calling,
built on LangGraph, served over FastAPI, with streaming responses over
WebSockets for near-zero perceived latency.

## Live demo

- **Frontend:** https://aatifullakhan.github.io/ai-product-copilot/frontend/
- **API docs:** https://ai-product-copilot.onrender.com/docs

> Hosted on Render's free tier — the backend spins down after inactivity, so
> the first request after a while can take ~50s to wake up. The live demo
> runs against Groq (see "Model backend" below) for real, tool-using replies.

## Stack

- **LangGraph** — ReAct agent graph with a `MemorySaver` checkpointer for
  per-session multi-turn memory
- **FastAPI** — REST + WebSocket API
- **Function-calling tools** — account lookup, invoice history, doc search,
  and support-ticket filing (`app/tools.py`)

## How it works

- `POST /chat` — send `{"session_id": "...", "message": "..."}`, get back
  the Copilot's reply. Repeated calls with the same `session_id` share
  conversation history automatically.
- `GET /sessions/{session_id}/history` — inspect everything the Copilot
  remembers for that session.
- `WS /ws/chat/{session_id}` — send `{"message": "..."}` and receive a
  stream of `{"type": "step", ...}` messages as the agent reasons (tool
  calls, tool results) followed by a final `{"type": "step", "role": "ai",
  ...}` and `{"type": "done"}`. This is real LangGraph step-by-step
  streaming, not the final answer chopped into fake chunks — a UI watching
  the socket sees tool calls land before the final answer.

## Model backend

The Copilot tries providers in this order, so it works whether you have a
free Groq key, a paid OpenAI key, or neither:

1. **`GROQ_API_KEY`** set → uses `ChatGroq` (default model
   `openai/gpt-oss-120b`, overridable via `GROQ_MODEL`). Groq's free tier is
   what the live demo above runs on.
2. **`OPENAI_API_KEY`** set → uses `ChatOpenAI` (default `gpt-4o-mini`,
   overridable via `OPENAI_MODEL`).
3. Neither set → falls back to a deterministic offline model, so the whole
   pipeline — including the test suite — still works with zero network
   access and zero API keys.

## Running locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs` for the REST API, or connect a WebSocket
client to `ws://localhost:8000/ws/chat/my-session`.

## Tests

```bash
pip install -r requirements.txt
pytest
```

## Docker

```bash
docker build -t ai-product-copilot .
docker run -p 8000:8000 ai-product-copilot
```
