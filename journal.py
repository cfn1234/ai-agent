"""日记写入流水线：存原文 → 向量化 → LLM 抽取 → 它消化（更新自我模型）。

对应方案「核心流程 2」。情绪 EMA（情绪天气混合）也在这里更新：
单篇烈性情绪只占 0.25 权重，覆盖不了长期状态。
矛盾不再走「提案-批准」流——矛盾是它的思考素材，直接进消化。
"""

import json
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import db
import prompts
from llm import LLMClient

EMOTION_ALPHA = 0.25  # 新情绪混入比例


@dataclass
class IngestResult:
    entry_id: int
    word_count: int
    extraction: dict = field(default_factory=dict)
    emotion: str = "平静"
    emotion_state: dict = field(default_factory=dict)
    persona_version: Optional[int] = None
    persona_change: str = ""


def ingest(conn, client: LLMClient, content: str) -> IngestResult:
    """同步全流程（CLI 用）。HTTP 侧拆成 store + digest 两步绕开长请求。"""
    entry_id = db.insert_journal(conn, content)
    return digest(conn, client, entry_id, content)


def digest(conn, client: LLMClient, entry_id: int, content: str) -> IngestResult:
    """慢速消化（约 30–120 秒）：抽取 → 向量化 → 入库 → 情绪 → 更新自我模型。

    原文必须已入库（entry_id 有效）。供 HTTP 后台任务与 CLI 复用。
    """
    word_count = len("".join(content.split()))

    # 2. 抽取
    existing = db.get_extractions(conn, ("wish", "value"), limit=60)
    extraction = _extract(conn, client, content, existing)

    # 3. 向量化：原文 + 抽出的愿望（愿望是对话检索的素材之一）
    wish_texts = [w for w in extraction.get("wishes", []) if isinstance(w, str)]
    vectors = client.embed([content] + wish_texts)
    db.insert_embedding(conn, "journal", entry_id, vectors[0])
    for text, vec in zip(wish_texts, vectors[1:]):
        extraction_id = db.insert_extraction(conn, entry_id, "wish", text)
        db.insert_embedding(conn, "wish", extraction_id, vec)

    # 4. 其余抽取结果入库（矛盾以 contradiction 类型留档，供消化）
    for fact in _str_list(extraction, "facts"):
        db.insert_extraction(conn, entry_id, "fact", fact)
    for value in _str_list(extraction, "values"):
        db.insert_extraction(conn, entry_id, "value", value)
    for c in extraction.get("contradictions", []):
        if isinstance(c, dict):
            db.insert_extraction(
                conn, entry_id, "contradiction", json.dumps(c, ensure_ascii=False)
            )

    # 5. 情绪：入库 + 更新光球混合状态
    emotion = extraction.get("emotion")
    if emotion not in prompts.EMOTIONS:
        emotion = "平静"
    db.insert_extraction(conn, entry_id, "emotion", emotion)
    state = _update_emotion_state(conn, emotion)
    db.save_weather_snapshot(conn, entry_id, state)  # 天气史：此刻的混合态落档

    # 6. 它消化：更新自我模型（AI 是主体，写入即生效）
    import persona  # 局部导入避免循环依赖
    try:
        version, change = persona.synthesize(conn, client)
    except Exception as e:  # 消化失败不丢日记
        version, change = None, f"消化失败（{e}），日记已安全入库，下次写入会补上"

    return IngestResult(
        entry_id=entry_id,
        word_count=word_count,
        extraction=extraction,
        emotion=emotion,
        emotion_state=state,
        persona_version=version,
        persona_change=change,
    )


def _extract(conn, client, content, existing) -> dict:
    existing_text = (
        "\n".join(f"- [{r['type']}] {r['content']}" for r in existing) or "（暂无）"
    )
    prompt = prompts.EXTRACTION.format(entry=content, existing=existing_text)
    data = client.chat_json([{"role": "user", "content": prompt}])
    # 容错：保证关键字段存在、类型正确
    data.setdefault("emotion", "平静")
    data.setdefault("wishes", [])
    data.setdefault("facts", [])
    data.setdefault("values", [])
    data.setdefault("contradictions", [])
    return data


def _str_list(data: dict, key: str) -> List[str]:
    return [x for x in data.get(key, []) if isinstance(x, str) and x.strip()]


def _update_emotion_state(conn, emotion: str) -> dict:
    state = db.emotion_state(conn)
    for k in state:
        state[k] *= 1 - EMOTION_ALPHA
    state[emotion] = state.get(emotion, 0.0) + EMOTION_ALPHA
    db.set_meta(conn, "emotion_state", json.dumps(state, ensure_ascii=False))
    return state
