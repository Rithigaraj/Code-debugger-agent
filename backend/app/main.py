from __future__ import annotations
import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.responses import JSONResponse

from .agent import Agent, AgentStep
from .agent.memory.store import SessionMemory

app = FastAPI(title="CodeDebug Agent", description="Autonomous AI Code Debugging Agent", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_start_time = time.time()

_agent: Agent | None = None
_sessions: dict[str, SessionMemory] = {}


def get_agent() -> Agent:
    global _agent
    if _agent is None:
        api_key = os.getenv("OPENAI_API_KEY", "")
        model = os.getenv("LLM_MODEL", "gpt-4o")
        _agent = Agent(api_key=api_key, model=model)
    return _agent


def get_session(session_id: str | None = None) -> SessionMemory:
    if session_id and session_id in _sessions:
        return _sessions[session_id]
    sid = session_id or str(uuid.uuid4())[:12]
    session = SessionMemory(sid)
    _sessions[sid] = session
    return session


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    code: str | None = None
    language: str = "auto"
    file_name: str | None = None


class AnalyzeRequest(BaseModel):
    code: str
    language: str = "auto"
    file_name: str | None = None


@app.get("/api/health")
async def health():
    agent = get_agent()
    return {
        "status": "ok",
        "version": "2.0.0",
        "llm_available": agent.llm.available,
        "llm_model": agent.llm.model,
        "tools_count": len(agent.tools.list_tools()),
        "active_sessions": len(_sessions),
        "uptime_seconds": round(time.time() - _start_time, 1),
    }


@app.get("/api/tools")
async def list_tools():
    agent = get_agent()
    return {"tools": agent.tools.list_tools()}


@app.get("/api/memory/patterns")
async def get_patterns(language: str | None = None):
    agent = get_agent()
    return {"patterns": agent.memory_store.get_patterns(language)}


@app.get("/api/memory/sessions")
async def get_sessions():
    agent = get_agent()
    return {"sessions": agent.memory_store.get_recent_sessions()}


@app.post("/api/analyze")
async def analyze_code(request: AnalyzeRequest):
    agent = get_agent()
    result = agent.tools.execute("analyze_code", {
        "code": request.code,
        "language": request.language,
        "file_name": request.file_name,
    })
    return json.loads(result)


@app.post("/api/chat")
async def chat(request: ChatRequest):
    agent = get_agent()
    session = get_session(request.session_id)

    if request.code:
        session.update_context(
            current_code=request.code,
            current_language=request.language,
            current_file=request.file_name,
        )

    result = agent.run_sync(request.message, session, request.code, request.language, request.file_name)
    return result


@app.post("/api/execute")
async def execute_code(request: AnalyzeRequest):
    agent = get_agent()
    result = agent.tools.execute("execute_code", {
        "code": request.code,
        "language": request.language or "python",
    })
    return json.loads(result)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    client_id = str(uuid.uuid4())[:8]

    try:
        await websocket.send_json({
            "type": "connected",
            "data": {"client_id": client_id, "message": "Connected to CodeDebug Agent v2"},
        })

        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type", "")

            if msg_type == "chat":
                agent = get_agent()
                session = get_session(data.get("session_id"))
                code = data.get("code")
                language = data.get("language", "auto")
                file_name = data.get("file_name")

                if code:
                    session.update_context(
                        current_code=code,
                        current_language=language,
                        current_file=file_name,
                    )

                await websocket.send_json({"type": "status", "data": {"message": "Agent is thinking..."}})

                for event in agent.run(data.get("message", ""), session, code, language, file_name):
                    await websocket.send_json(event)
                    await asyncio.sleep(0.05)

            elif msg_type == "analyze":
                agent = get_agent()
                await websocket.send_json({"type": "status", "data": {"message": "Analyzing..."}})
                result = agent.tools.execute("analyze_code", {
                    "code": data.get("code", ""),
                    "language": data.get("language", "auto"),
                    "file_name": data.get("file_name"),
                })
                await websocket.send_json({"type": "analysis_result", "data": json.loads(result)})

            elif msg_type == "tool_execute":
                agent = get_agent()
                tool_name = data.get("tool_name", "")
                tool_args = data.get("arguments", {})
                result = agent.tools.execute(tool_name, tool_args)
                await websocket.send_json({"type": "tool_result", "data": json.loads(result)})

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong", "data": {}})

    except WebSocketDisconnect:
        pass
    except Exception:
        pass


FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if FRONTEND_DIR.exists():
    if (FRONTEND_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = FRONTEND_DIR / full_path
        if file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(FRONTEND_DIR / "index.html"))
