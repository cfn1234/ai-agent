"""FastAPI 本体（M1）：把 CLI 的全部能力搬到 HTTP，智能零改动。

只绑 127.0.0.1——这是个人应用，不对外。

端点：
  GET  /                前端单页
  GET  /api/status      它的状态（心智版本/日记数/对话数/情绪混合态）
  GET  /api/persona     自我模型全文 + 成长日志
  POST /api/journal     写日记（秒回：只存原文，消化转后台任务）
  GET  /api/journal/{id}/digest 轮询该日记的消化结果（done/failed/digesting）
  POST /api/chat        对话（SSE 流式返回）

消化放后台的原因：WKWebView 对请求有 ~60 秒硬超时，而消化要 30–120 秒，
同步等待必然被掐断（2026-11-19 的连环「假失败」就是它）。
"""

import json
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import chat
import db
import journal
import persona
from llm import LLMClient, LLMError

app = FastAPI(title="未来的我")

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# 内存态消化进度：entry_id -> {"status": "digesting"|"done"|"failed", ...}
# 服务重启即失——前端轮询 404 时以 /api/status 的版本号为兜底真相。
DIGESTS: dict = {}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


APP_VERSION = "0.2.0"  # 每次改完代码 bump 这里；状态栏可见，确认更新已生效


def _status_payload(conn) -> dict:
    current = db.get_current_persona(conn)
    state = db.emotion_state(conn)
    total = sum(state.values()) or 1.0
    mix = {k: round(v / total, 3) for k, v in sorted(state.items(), key=lambda kv: -kv[1]) if v / total > 0.005}
    return {
        "app_version": APP_VERSION,
        "persona": {
            "version": current["version"] if current else 0,
            "change_summary": current["change_summary"] if current else "",
        },
        "entries": db.count_entries(conn),
        "conversations": db.count_conversations(conn),
        "latest_emotion": db.latest_emotion(conn),
        "mix": mix,
    }


@app.get("/api/status")
def status():
    conn = db.connect()
    try:
        return _status_payload(conn)
    finally:
        conn.close()


@app.get("/api/persona")
def get_persona():
    conn = db.connect()
    try:
        current = db.get_current_persona(conn)
        return {
            "current": dict(current) if current else None,
            "history": [
                {"version": r["version"], "change_summary": r["change_summary"], "created_at": r["created_at"]}
                for r in db.get_persona_history(conn, limit=20)
            ],
        }
    finally:
        conn.close()


class JournalBody(BaseModel):
    content: str


def _digest_payload(result) -> dict:
    return {
        "entry_id": result.entry_id,
        "word_count": result.word_count,
        "emotion": result.emotion,
        "mix": {k: v for k, v in sorted(result.emotion_state.items(), key=lambda kv: -kv[1])[:4]},
        "wishes": result.extraction.get("wishes", []),
        "facts": result.extraction.get("facts", []),
        "values": result.extraction.get("values", []),
        "contradictions": len(result.extraction.get("contradictions", [])),
        "persona_version": result.persona_version,
        "persona_change": result.persona_change,
    }


def _run_digest(entry_id: int, content: str):
    """后台消化：独立连接（沿用「一个使用者一条连接」的项目惯例），结果落内存进度表。"""
    conn = db.connect()
    try:
        client = LLMClient()
        result = journal.digest(conn, client, entry_id, content)
        DIGESTS[entry_id] = {"status": "done", "result": _digest_payload(result)}
    except Exception as e:  # 消化失败不丢日记：原文已入库，进度表记失败原因
        DIGESTS[entry_id] = {"status": "failed", "error": f"{type(e).__name__}: {e}"}
    finally:
        conn.close()


@app.post("/api/journal")
def write_journal(body: JournalBody, background: BackgroundTasks):
    if not body.content.strip():
        raise HTTPException(400, "空日记")
    conn = db.connect()
    try:
        entry_id = db.insert_journal(conn, body.content)  # 秒回：只存原文（不可变）
    finally:
        conn.close()
    DIGESTS[entry_id] = {"status": "digesting"}
    background.add_task(_run_digest, entry_id, body.content)
    return {"entry_id": entry_id, "status": "digesting"}


@app.get("/api/journal/{entry_id}/digest")
def get_digest(entry_id: int):
    d = DIGESTS.get(entry_id)
    if d is None:
        raise HTTPException(404, "没有该日记的消化记录（服务重启过？以 /api/status 为准）")
    return d


class ChatBody(BaseModel):
    content: str
    conversation_id: int | None = None


@app.post("/api/chat")
def chat_endpoint(body: ChatBody):
    if not body.content.strip():
        raise HTTPException(400, "空消息")

    conn = db.connect()

    def error_close(message: str):
        conn.close()
        raise HTTPException(502, message)

    try:
        client = LLMClient()
        system_prompt = persona.mirror_system_prompt(conn)
        conversation_id = body.conversation_id or db.create_conversation(conn)
        db.add_message(conn, conversation_id, "user", body.content)
        snippets = chat._retrieve_snippets(conn, client, body.content)
        messages = chat._assemble(system_prompt, conn, conversation_id, snippets)
    except LLMError as e:
        error_close(str(e))

    def event_stream():
        def sse(payload: dict) -> str:
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        yield sse({"type": "meta", "conversation_id": conversation_id})
        parts = []
        try:
            for delta in client.chat_stream(messages):
                parts.append(delta)
                yield sse({"type": "delta", "text": delta})
            db.add_message(conn, conversation_id, "assistant", "".join(parts))
            yield sse({"type": "done", "length": len("".join(parts))})
        except LLMError as e:
            if parts:
                db.add_message(conn, conversation_id, "assistant", "".join(parts))
            yield sse({"type": "error", "message": str(e)})
        finally:
            conn.close()

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
