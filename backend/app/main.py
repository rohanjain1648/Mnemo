from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import alibaba_cloud
from .config import settings
from .demo_script import DEMO_SCRIPT, DEMO_TITLE
from .pipeline import MemoryAgent
from .ws_manager import WSManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("mnemo")

app = FastAPI(title="Mnemo — MemoryAgent", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

ws_manager = WSManager()
agent = MemoryAgent(ws_manager)

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


# ------------------------------------------------------------------ schemas
class MessageIn(BaseModel):
    speaker: str = "You"
    text: str


class AskIn(BaseModel):
    question: str


class SessionIn(BaseModel):
    title: str = "New session"


# ------------------------------------------------------------------ websocket
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    await ws.send_json({"type": "snapshot", "data": agent.snapshot()})
    try:
        while True:
            await ws.receive_text()  # keep-alive; clients send via REST
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)


# ------------------------------------------------------------------ rest api
@app.get("/api/state")
async def state():
    return agent.snapshot()


@app.post("/api/message")
async def message(body: MessageIn):
    """Send a message to the agent — it remembers, recalls, and replies."""
    return await agent.chat(body.speaker, body.text)


@app.post("/api/ask")
async def ask(body: AskIn):
    return {"answer": await agent.ask(body.question)}


@app.post("/api/forget")
async def forget():
    text = await agent.forget_last_offrecord()
    return {"forgotten": text}


@app.post("/api/end-session")
async def end_session():
    return await agent.end_session_learn()


@app.post("/api/new-session")
async def new_session(body: SessionIn):
    await agent.new_session(body.title)
    return {"ok": True}


@app.post("/api/demo/play")
async def play_demo():
    async def run():
        await agent.new_session(DEMO_TITLE)
        await asyncio.sleep(0.4)
        for text in DEMO_SCRIPT:
            await agent.chat("You", text)
            await asyncio.sleep(2.2)  # cinematic pacing (agent replies each turn)
    asyncio.create_task(run())
    return {"ok": True, "turns": len(DEMO_SCRIPT)}


# ------------------------------------------------------------------ health
@app.get("/healthz")
async def healthz():
    return {"ok": True, "qwen": settings.qwen_enabled, "alibaba_cloud": alibaba_cloud.describe()}


# ------------------------------------------------------------------ frontend
# Serve the built Vite + React app (frontend/dist) with SPA fallback.
# In dev, run `npm run dev` in frontend/ instead (it proxies /api and /ws).
DIST = FRONTEND / "dist"

if DIST.exists():
    assets = DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/")
    async def index():
        return FileResponse(str(DIST / "index.html"))

    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        if full_path.startswith(("api", "ws", "assets", "healthz")):
            raise HTTPException(status_code=404)
        candidate = DIST / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(DIST / "index.html"))  # client-side routing
else:
    @app.get("/")
    async def index_dev():
        return {
            "msg": "Frontend not built. Run `npm install && npm run build` in "
                   "mnemo/frontend, or `npm run dev` for hot-reload.",
        }
