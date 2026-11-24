"""「镜中我」M0 CLI。

镜中我从你的日记里照出来：没有访谈、没有宪章、没有需要你批准的东西。
你只管写，镜子只管照见。

命令一览：
  python main.py journal [file]      写日记（无参数进多行输入模式）
  python main.py chat                对话镜子（白纸期也能聊，它会如实说镜子还空着）
  python main.py persona             看当前的镜中画像 + 演变日志
  python main.py persona reset       抹掉画像，回到白纸
  python main.py status              镜子现在的状态（画像/情绪/情绪天气）
  python main.py stats               成功标准统计（12 周主动对话数）
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import chat
import db
import journal
import persona
from llm import LLMClient, LLMError


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    rest = sys.argv[2:]

    if cmd in ("help", "-h", "--help"):
        print(__doc__)
        return
    if cmd == "journal":
        run(journal_command, needs_llm=True, file_arg=_positional(rest))
    elif cmd == "chat":
        run(chat.start_chat, needs_llm=True)
    elif cmd == "persona":
        if "reset" in rest:
            run(persona.reset, needs_llm=False)
        else:
            run(persona.view, needs_llm=False)
    elif cmd == "status":
        run(status_command, needs_llm=False)
    elif cmd == "stats":
        run(stats_command, needs_llm=False)
    else:
        print(f"未知命令: {cmd}\n")
        print(__doc__)


def run(fn, needs_llm: bool, **kwargs):
    """统一接线：建连接、按需建客户端、跑命令、收尾。"""
    conn = db.connect()
    try:
        client = LLMClient() if needs_llm else None
        fn(conn, client, **kwargs)
    except LLMError as e:
        print(f"\n✋ {e}")
        sys.exit(1)
    finally:
        conn.close()


# ------------------------------------------------------------------ journal

def journal_command(conn, client, file_arg=None):
    content = _read_journal(file_arg)
    if not content.strip():
        print("空日记，未保存。")
        return
    print("\n日记已保存，镜子正在消化……（抽取 + 向量化 + 更新画像）")
    result = journal.ingest(conn, client, content)
    _report_ingest(result)


def _read_journal(file_arg=None) -> str:
    if file_arg:
        return Path(file_arg).read_text(encoding="utf-8")
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if editor and sys.stdin.isatty():
        with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as f:
            path = f.name
        subprocess.run([editor, path], check=True)
        text = Path(path).read_text(encoding="utf-8")
        os.unlink(path)
        return text
    print("写下今天的日记（多行输入，单独一行 . 结束）：")
    print("提示：想用顺手的编辑器，可设 $EDITOR 或用 python main.py journal <文件路径>\n")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == ".":
            break
        lines.append(line)
    return "\n".join(lines)


def _report_ingest(result):
    e = result.extraction
    print(f"\n{'─' * 56}")
    print(f"📝 日记 #{result.entry_id} 已入库（{result.word_count} 字）")
    for label, key in (("愿望", "wishes"), ("状态", "facts"), ("价值", "values")):
        items = [x for x in e.get(key, []) if isinstance(x, str)]
        if items:
            print(f"  {label}：" + "；".join(items))
    if e.get("contradictions"):
        print(f"  矛盾：镜子照见了 {len(e['contradictions'])} 处与既有记录的张力")
    print(f"\n🎨 本次情绪判定：{result.emotion}")
    top = sorted(result.emotion_state.items(), key=lambda kv: -kv[1])[:3]
    mix = "，".join(f"{k} {v / sum(result.emotion_state.values()):.0%}" for k, v in top if v > 0.01)
    print(f"   情绪天气（长期混合）：{mix}")
    if result.persona_version:
        print(f"\n🧠 镜子消化了这篇日记，画像更新到 v{result.persona_version}")
        print(f"   {result.persona_change}")
    else:
        print(f"\n⚠ {result.persona_change}")
    print(f"{'─' * 56}")
    print("想跟镜中我聊聊？python main.py chat")


# ------------------------------------------------------------------ status

def status_command(conn, client):
    print("镜子的状态")
    print(f"{'─' * 56}")
    current = db.get_current_persona(conn)
    if current:
        print(f"画像：v{current['version']}（{current['created_at']} 消化）")
        print(f"  {current['change_summary'][:60]}")
    else:
        print("画像：白纸（写下第一篇日记，第一笔就照进来）")
    n = db.count_entries(conn)
    print(f"日记：{n} 篇")
    print(f"对话：{db.count_conversations(conn)} 次")
    emotion = db.latest_emotion(conn)
    if emotion:
        state = db.emotion_state(conn)
        top = sorted(state.items(), key=lambda kv: -kv[1])[:3]
        mix = "，".join(f"{k} {v / sum(state.values()):.0%}" for k, v in top if v > 0.01)
        print(f"情绪：最近一篇 → {emotion}；情绪天气 → {mix}")
    else:
        print("情绪：还没有日记，镜面平静")
    print("\n看完整的镜中画像：python main.py persona")


# ------------------------------------------------------------------ stats

def stats_command(conn, client):
    print("成功标准统计（我主动找镜子 > 镜子找我）")
    print(f"{'─' * 56}")
    rows = db.weekly_conversation_counts(conn, weeks=12)
    if not rows:
        print("还没有对话记录。判「活」的线：≥ 每周 3 次主动发起；")
        print("判「死」的线：连续 4 周 < 每周 1 次。以 v1 可用日起算 12 周。")
        return
    for r in rows:
        year, week = r["week"].split("-")
        print(f"  {year} 年第 {int(week)} 周：{r['cnt']} 次")
    print("\n提示：正式判定以 v1（M1 光球版）可用日起算 12 周。")


def _positional(args):
    for a in args:
        if not a.startswith("-"):
            return a
    return None


if __name__ == "__main__":
    main()
