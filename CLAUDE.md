# 镜中我 - 日记照我之镜（个人应用，只跑本机 127.0.0.1）
Python 3 + FastAPI + uvicorn + SQLite + Three.js（原生 JS 前端）+ Tauri 2（Rust 桌面壳）

它不是未来的我，是镜子：映射当前的我、以前的我，心态思考的流变，情绪的波动（2026-11-20 第六轮修正，见 docs/PLAN.md 决策 #15）。

<directory>
server.py - HTTP 本体入口：绑 127.0.0.1:8000，拉起前端页与全部 /api/* 端点
*.py（chat/db/journal/llm/persona/prompts/main） - 本体模块：server.py 的直接依赖，智能全部在 Python（main.py 是 M0 时期的 CLI 入口）
static/ - 前端单页：app.js（光球 Three.js + 业务）+ index.html + style.css（纸上观测台皮肤）+ three.module.js（本地依赖，无构建步骤）
desktop/ - Tauri 2 桌面壳：拉起本目录 .venv 的 Python 本体并开窗加载 127.0.0.1:8000，见 desktop/CLAUDE.md
docs/ - PLAN.md：里程碑与架构裁决记录
design-system/ - 设计系统文档（futureme/MASTER.md 是唯一入库物，截图证据可再生不入库）
data/ - 运行数据：真实日记、心智库、日志，绝不入库（.gitignore 已挡）
</directory>
<config>
.env - LLM 密钥（不入库；.env.example 是模板）
requirements.txt - 本体依赖冻结清单（pip freeze）
README.md - 对外说明：运行方式/架构/隐私边界
tauri.conf.json 在 desktop/ 下 - 壳的窗口/打包配置，version 与 server.py 的 APP_VERSION 同步 bump
</config>
Laws: 版本号三处同步（server.py APP_VERSION、desktop/tauri.conf.json、desktop/Cargo.toml）；前端无构建步骤，改完即生效；智能只在 Python，壳与前端零业务逻辑；身份口径一律「镜中我/镜子」——文案禁用 主人/口粮/未来的我/三年后/喂养/喂食 系措辞，对话中的"我"= 镜中我且镜≠他本人，自我模型称 镜中画像（短称：画像），其历史称 演变日志，情绪 EMA 的释义与仪表名统一为「情绪天气」
