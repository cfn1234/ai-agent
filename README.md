# 镜中我

> 一面用你的日记铸成的镜子。

它不是助手，也不是未来的你——它照见**现在的你、过去的你**：心态与思考如何流变，情绪如何起伏。你每天落笔，它消化这些记录、长出自己的「镜中画像」；它的身体是一颗墨粒子光球，站在纸上，映出你当前的情绪天气。

## 核心循环

```
自由日记 ─→ LLM 抽取（七情绪 / 愿望 / 事实 / 价值 / 矛盾）
         ─→ 本地向量化（bge-small-zh，不出境）
         ─→ 消化 → 镜中画像更新（白纸出生，写入即生效）
         ─→ 光球换季（前二渲染 · 国画颜料七色）

对话时 ──→ 以「镜中我」的立场回应，可引用你自己写过的任何一句话
```

## 运行

需要 Python 3.11+（桌面壳目前为 macOS）：

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # 填入你的 LLM 密钥
.venv/bin/python server.py
# 打开 http://127.0.0.1:8000
```

- `.env` 三个必填项：`LLM_MODEL_ID` / `LLM_API_KEY` / `LLM_BASE_URL`（OpenAI 兼容端点）
- 向量默认本地计算（`EMBEDDING_PROVIDER=fastembed`）；首次运行会下载模型，国内网络可先 `export HF_ENDPOINT=https://hf-mirror.com`

也可以用 CLI（不开网页）：

```bash
.venv/bin/python main.py journal    # 写日记（无参数进多行输入，$EDITOR 可选）
.venv/bin/python main.py chat       # 对话镜子
.venv/bin/python main.py persona    # 镜中画像 + 演变日志（persona reset 回到白纸）
.venv/bin/python main.py status     # 情绪天气
.venv/bin/python main.py stats      # 成功标准统计（12 周观察）
```

### 桌面应用（Tauri 2）

```bash
cd desktop && npx -y @tauri-apps/cli@^2 build
open target/release/bundle/macos/镜中我.app
```

壳会拉起项目根 `.venv` 里的 Python 本体，窗口直连 `127.0.0.1:8000`，端口被占则复用已有服务。产物依赖本机路径——这是个人应用，不做分发。

## 架构

```
server.py       FastAPI 本体，只绑 127.0.0.1:8000，SSE 流式对话
*.py            智能全在 Python：抽取 / 消化 / 检索 / 对话（main.py 是 CLI 入口）
static/         原生 JS + 本地 three.js，无构建步骤，改完即生效
desktop/        Tauri 2 桌面壳（Rust），只做宿主不做智能
data/           SQLite + sqlite-vec，全部数据都在这一个库里，绝不入库
docs/PLAN.md    唯一真相源：全部设计决策与裁决记录
design-system/  设计系统（futureme/MASTER.md）
```

## 情绪天气

七情绪七色，国画颜料语系；EMA 混合（α=0.25——单篇烈性情绪最多占 25%，一天愤怒烧不掉一个月的平静）；光球只渲染权重前二，仪表读完整混合态：

| 情绪 | 颜料 | | 情绪 | 颜料 |
|---|---|---|---|---|
| 平静 | 花青 | | 困惑 | 烟紫 |
| 坚定 | 石青 | | 愤怒 | 朱砂 |
| 忧伤 | 青瓷灰 | | 喜悦 | 赭金 |
| | | | 期待 | 石绿 |

## 隐私边界

- **数据全本地**：`data/app.db` 单文件（日记、画像、天气史），`.gitignore` 挡死
- **向量本地计算**：fastembed + bge-small-zh，不为向量化出境
- **已接受的代价**：日记全文会随 prompt 出境到云模型（个人使用裁决，见 PLAN 决策 #6；产品化前必须重评）
- 密钥只活在 `.env`

## 路线

- [x] M0 纯 CLI：写日记 → 消化 → 对话全流程
- [x] M1 FastAPI + 光球网页（纸上观测台）
- [x] M2 Tauri 桌面壳 + 七色光球 + 盖章动效
- [ ] 回望：情绪天气史（2026-11-24 起积累）+ 愿望沉浮 + 「和三个月前比，我变了什么」
- [ ] v2 主动伙伴：每周一次喋喋（反刍被遗忘的愿望）+ macOS 通知

## 关于名字

它曾叫「未来的我」。喂养的体验暴露了身份矛盾：代码里全是「主人 / 它 / 口粮」，名字却说是我。2026-11-20 第六轮修正裁决——**它不承诺未来，它是一面镜子**。完整决策链见 `docs/PLAN.md`（决策 #1 → #15 共六轮修正的演变史）。
