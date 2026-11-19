"""对话镜子（v1 唯一职能）。

每次回应三部分拼装：系统提示（身份+自我模型）+ 素材上下文（检索 top-k）+ 会话历史。
流式返回；回应中引用日记时注明出处日期。
白纸期（还没写过日记）也能对话——它会诚实地说它还小。
"""

from datetime import datetime
from typing import List

import db
import persona
import prompts
from llm import LLMClient, LLMError

TOP_K = 5
MAX_SNIPPET_CHARS = 600
HISTORY_TURNS = 10


def start_chat(conn, client: LLMClient) -> None:
    system_prompt = persona.mirror_system_prompt(conn)
    conversation_id = db.create_conversation(conn)

    current = db.get_current_persona(conn)
    growth = f"心智 v{current['version']}" if current else "白纸期（它刚出生，还没消化过日记）"
    n_entries = db.count_entries(conn)

    print("══════════════════════════════════════════════════════════")
    print(f" 对话开始（{growth}，日记 {n_entries} 篇）。输入 exit 退出")
    print("══════════════════════════════════════════════════════════")
    try:
        while True:
            try:
                question = input("\n你> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not question:
                continue
            if question.lower() in ("exit", "quit", "退出"):
                break

            db.add_message(conn, conversation_id, "user", question)
            snippets = _retrieve_snippets(conn, client, question)
            messages = _assemble(system_prompt, conn, conversation_id, snippets)

            print("\n三年后的我> ", end="", flush=True)
            parts: List[str] = []
            try:
                for delta in client.chat_stream(messages):
                    print(delta, end="", flush=True)
                    parts.append(delta)
            except LLMError as e:
                print(f"\n⚠ {e}")
                continue
            print()
            db.add_message(conn, conversation_id, "assistant", "".join(parts))
    finally:
        db.close_conversation(conn, conversation_id)
        print("\n对话已存档。他记着这次交谈。")


def _retrieve_snippets(conn, client: LLMClient, question: str) -> str:
    """向量检索 top-k 日记原文与愿望，格式化为带日期的素材片段。"""
    try:
        query_vec = client.embed([question])[0]
        hits = db.search_similar(conn, query_vec, k=TOP_K)
    except LLMError as e:
        print(f"⚠ 检索失败（本次回应将没有日记素材）：{e}")
        return "（检索失败，本次无素材）"

    lines = []
    for source_type, source_id, _distance in hits:
        if source_type == "journal":
            row = conn.execute(
                "SELECT created_at, content FROM journal_entries WHERE id = ?",
                (source_id,),
            ).fetchone()
            if row:
                date = _short_date(row["created_at"])
                lines.append(f"【{date}的日记】\n{row['content'][:MAX_SNIPPET_CHARS]}")
        elif source_type == "wish":
            row = db.get_extraction(conn, source_id)
            if row:
                lines.append(f"【他说过的愿望】\n{row['content']}")
    if not lines:
        return "（暂无相关日记）"
    return "\n\n".join(lines)


def _assemble(system_prompt, conn, conversation_id, snippets) -> List[dict]:
    messages = [{"role": "system", "content": system_prompt}]
    if snippets:
        messages.append({
            "role": "system",
            "content": prompts.CONTEXT_BLOCK.format(snippets=snippets),
        })
    for row in db.get_messages(conn, conversation_id, limit=HISTORY_TURNS):
        messages.append({"role": row["role"], "content": row["content"]})
    return messages


def _short_date(created_at: str) -> str:
    """'2026-11-12 10:00:00' → '11月12日'，供引用出处。"""
    try:
        return datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S").strftime("%-m月%-d日")
    except ValueError:
        return created_at
