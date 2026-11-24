# desktop/
> L2 | Parent: /CLAUDE.md（Tauri 2 桌面壳：拉起 Python 本体并承载窗口，智能为零）

## Member list
src/main.rs: 壳的全部逻辑——端口探测复用、spawn .venv/bin/python server.py（SIGTERM 收尾）、等后端就绪再亮窗；项目根硬编码 DEFAULT_PROJECT_ROOT，可用 FUTUREME_HOME 覆盖
tauri.conf.json: 窗口（1280x880 加载 http://127.0.0.1:8000）与打包配置；bundle targets 只有 app（本机壳不做 dmg）；version 与 server.py 的 APP_VERSION 同步
Cargo.toml / Cargo.lock: crate futureme-desktop 清单，依赖仅 tauri + libc
build.rs: tauri-build 标准钩子，生成 gen/
icons/: 打包用图标集（icon.icns 为 macOS 主图标，由定稿脚本产出，2026-11-19 与脉冲定稿同批）
gen/ target/: 生成物与构建产物，不入库
app-icon.png: 定稿源图 1024（脉冲：深墨蓝底 + 心电光脉冲）
icon-preview.png icon-drafts.png: 预览图与草稿图，非构建输入
icon-redesign/: 图标重设计过程档案（草稿、备选 final、orb-brand.spec.json），已定稿冻结
gen_icons.py make_icon.py icon_drafts.py icon_redesign_drafts.py icon_redesign_final.py icon_redesign_round2.py icon_redesign_final_pulse.py: 图标纯代码渲染脚本链（numpy+Pillow+scipy，desktop/.venv 运行——root .venv 无 scipy）；定稿是 icon_redesign_final_pulse.py，其余是历史轮次
.venv/: 图标渲染专用虚拟环境（scipy 1.13.1 等），不入库

## 打包
在 desktop/ 下 `npx -y @tauri-apps/cli@^2 build`，产物在 target/release/bundle/macos/镜中我.app。壳依赖本机项目根的 .venv 与源码，产物不可移植。

[PROTOCOL]: Update this header on change, then check CLAUDE.md
