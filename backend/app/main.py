from __future__ import annotations
import asyncio
import json
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.responses import JSONResponse

from .config import (
    HOST, PORT, DEBUG, DATA_DIR, UPLOADS_DIR, SUPPORTED_LANGUAGES, MAX_FILE_UPLOAD_SIZE,
)
from .schemas import (
    AnalyzeRequest, AnalysisResult, ChatRequest, ChatResponse,
    ApplyFixRequest, FileUploadResponse, HealthResponse, WebSocketMessage,
)
from .analyzers.engine import debug_code, generate_fix_suggestions, summarize_results
from .languages.detect import detect_language
from .chat_service import process_chat_message

app = FastAPI(
    title="CodeDebug Agent",
    description="Multi-language code debugging agent with AI-powered analysis",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_start_time = time.time()

connected_clients: dict[str, WebSocket] = {}


@app.on_event("startup")
async def startup():
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"CodeDebug Agent started on {HOST}:{PORT}")


@app.get("/api/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        version="1.0.0",
        supported_languages=list(SUPPORTED_LANGUAGES.keys()),
        uptime_seconds=round(time.time() - _start_time, 1),
    )


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze_code(request: AnalyzeRequest):
    result = debug_code(request.code, request.language, request.file_name)
    return result


@app.post("/api/debug", response_model=AnalysisResult)
async def debug_endpoint(request: AnalyzeRequest):
    result = debug_code(request.code, request.language, request.file_name)
    fixes = generate_fix_suggestions(result, request.code)
    return result


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    return process_chat_message(request)


@app.post("/api/upload", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > MAX_FILE_UPLOAD_SIZE:
        return JSONResponse(
            status_code=413,
            content={"error": f"File too large. Max size: {MAX_FILE_UPLOAD_SIZE} bytes"},
        )

    file_path = UPLOADS_DIR / file.filename
    file_path.write_bytes(content)

    language = detect_language(content.decode("utf-8", errors="ignore"), file.filename)

    return FileUploadResponse(
        file_name=file.filename,
        language=language,
        size=len(content),
        encoding="utf-8",
    )


@app.post("/api/upload-and-analyze")
async def upload_and_analyze(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > MAX_FILE_UPLOAD_SIZE:
        return JSONResponse(
            status_code=413,
            content={"error": f"File too large. Max size: {MAX_FILE_UPLOAD_SIZE} bytes"},
        )

    code_text = content.decode("utf-8", errors="ignore")
    language = detect_language(code_text, file.filename)
    result = debug_code(code_text, language, file.filename)
    fixes = generate_fix_suggestions(result, code_text)

    return {
        "file_name": file.filename,
        "language": language,
        "analysis": result.model_dump(),
        "fixes": fixes,
    }


@app.get("/api/languages")
async def list_languages():
    return {
        "languages": {
            lang: {
                "extensions": info["extensions"],
                "analyzer": info["analyzer"],
            }
            for lang, info in SUPPORTED_LANGUAGES.items()
        }
    }


@app.post("/api/analyze/batch")
async def analyze_batch(files: list[AnalyzeRequest]):
    results = []
    for f in files:
        result = debug_code(f.code, f.language, f.file_name)
        results.append(result)
    summary = summarize_results(results)
    return {
        "results": [r.model_dump() for r in results],
        "summary": summary,
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    client_id = str(uuid.uuid4())[:8]
    connected_clients[client_id] = websocket

    try:
        await websocket.send_json({
            "type": "connected",
            "data": {"client_id": client_id, "message": "Connected to CodeDebug Agent"},
        })

        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type", "")

            if msg_type == "analyze":
                code = data.get("code", "")
                language = data.get("language", "auto")
                file_name = data.get("file_name")

                await websocket.send_json({"type": "analyzing", "data": {"message": "Analyzing code..."}})

                result = debug_code(code, language, file_name)
                fixes = generate_fix_suggestions(result, code)

                await websocket.send_json({
                    "type": "result",
                    "data": {
                        "analysis": result.model_dump(),
                        "fixes": fixes,
                    },
                })

            elif msg_type == "chat":
                request = ChatRequest(
                    session_id=data.get("session_id"),
                    message=data.get("message", ""),
                    code=data.get("code"),
                    language=data.get("language", "auto"),
                    file_name=data.get("file_name"),
                )
                response = process_chat_message(request)
                await websocket.send_json({
                    "type": "chat_response",
                    "data": response.model_dump(),
                })

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong", "data": {}})

    except WebSocketDisconnect:
        connected_clients.pop(client_id, None)
    except Exception:
        connected_clients.pop(client_id, None)


FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = FRONTEND_DIR / full_path
        if file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(FRONTEND_DIR / "index.html"))
