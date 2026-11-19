"""自我模型：它自己消化记录、自己生长的心智。

设计要点（对应用户的方向修正）：
- 白纸出生：没有访谈，第一篇日记开始生长
- AI 是主体：新版本写入即生效，不需要任何人批准
- 用户保留的两个权力：看（view）和 重置（reset）
"""

from typing import Optional, Tuple

import db
import prompts
from llm import LLMClient


def synthesize(conn, client: LLMClient) -> Tuple[Optional[int], str]:
    """消化自上次以来的全部新碎片，更新自我模型。返回 (新版本号, 变化摘要)。

    在每篇日记入库后调用。没有新碎片时直接返回当前状态（不空转）。
    """
    current = db.get_current_persona(conn)
    cursor = current["up_to_extraction_id"] if current else 0
    fragments = db.get_extractions_since(conn, cursor)
    if not fragments:
        return (current["version"] if current else None), "无新记录，心智未变"

    state = db.emotion_state(conn)
    top = sorted(state.items(), key=lambda kv: -kv[1])[:3]
    emotion_text = "，".join(f"{k} {v / sum(state.values()):.0%}" for k, v in top if v > 0.01) or "平静"

    prompt = prompts.SELF_MODEL_SYNTHESIS.format(
        version_label=f"v{current['version']}" if current else "尚无——你刚出生，这是第一口粮",
        previous=current["content"] if current else "（空白。这是你第一次形成自我认知）",
        fragments="\n".join(
            f"- [{r['type']}] {r['content']}" for r in fragments
        ),
        emotion_state=emotion_text,
    )
    data = client.chat_json([{"role": "user", "content": prompt}])
    content = data.get("content", "").strip()
    change = data.get("change_summary", "（未提供摘要）").strip()
    if not content:
        return (current["version"] if current else None), "消化失败，心智保持原样"

    version = db.save_persona_version(conn, content, change, db.get_max_extraction_id(conn))
    return version, change


def mirror_system_prompt(conn) -> str:
    """拼装对话镜子的系统提示。白纸期（无版本）给出诚实的出生说明。"""
    current = db.get_current_persona(conn)
    if current:
        persona_text = current["content"]
        version_label = f"（v{current['version']}，{current['created_at']} 消化更新）"
    else:
        persona_text = (
            "（空白——你刚出生，还没有消化过任何日记。如果他已经写了日记而这里仍是空白，"
            "说明消化流程还没跑过。）"
        )
        version_label = ""
    return prompts.MIRROR_SYSTEM.format(
        version_label=version_label,
        persona=persona_text,
    )


def view(conn, client=None) -> None:
    """CLI：看它当前的心智 + 成长日志。"""
    current = db.get_current_persona(conn)
    if not current:
        print("它还是白纸——没有消化过任何记录。写下第一篇日记它就开始生长：")
        print("  python main.py journal")
        return
    print(f"它的自我认知（v{current['version']}，{current['created_at']} 消化）")
    print(f"{'═' * 56}")
    print(current["content"])
    print(f"{'═' * 56}")
    print("\n成长日志（最近的在前）：")
    for row in db.get_persona_history(conn, limit=8):
        print(f"  v{row['version']}  {row['created_at']}  {row['change_summary']}")
    print("\n想让它忘掉一切从头生长：python main.py persona reset")


def reset(conn, client=None) -> None:
    answer = input("确认抹掉它的全部自我认知、回到白纸？此操作不可撤销。[y/N] ")
    if answer.strip().lower() == "y":
        db.reset_persona(conn)
        print("已重置。它什么都不记得了——下一篇日记就是它的第一口粮。")
    else:
        print("未重置。")
