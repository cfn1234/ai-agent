// 「镜中我」macOS 桌面壳（M2）。
/**
 * [INPUT]: 依赖 tauri 2（窗口/事件/状态）与 libc（SIGTERM/SIGKILL）；运行时依赖项目根
 *   的 .venv/bin/python 与 server.py（DEFAULT_PROJECT_ROOT 硬编码，FUTUREME_HOME 可覆盖）
 * [OUTPUT]: 提供 main() —— 壳的唯一入口，无导出
 * [POS]: desktop/ 唯一源文件；是 Python 本体的宿主而非其一部分，与 static/ 前端仅通过
 *   http://127.0.0.1:8000 单向连接（见 docs/PLAN.md：智能全部留在 Python，壳只做展示）
 * [PROTOCOL]: Update this header on change, then check CLAUDE.md
 *
 * 职责只有两件事：拉起本地 Python 本体（退出时收掉）、开窗加载 127.0.0.1:8000（同源直连，前端零改动）。
 * 端口已被占用时不重复拉起（手动 dev server 或上一实例仍在），直接复用；
 * 后端就绪后才亮窗（避免白屏闪烁）；SIGTERM 收尾让 uvicorn 落盘日记，3 秒不退再 SIGKILL。
 */

use std::net::TcpStream;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent};

/// FUTUREME_HOME 可覆盖项目根目录（默认即本机项目路径）。
const DEFAULT_PROJECT_ROOT: &str = "/Users/caofengnian/work/project/python/ai-agent";
const HOST: &str = "127.0.0.1";
const PORT: u16 = 8000;
const STARTUP_TIMEOUT: Duration = Duration::from_secs(90);

struct BackendProcess(Mutex<Option<Child>>);

fn project_root() -> PathBuf {
    std::env::var("FUTUREME_HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(DEFAULT_PROJECT_ROOT))
}

fn port_open() -> bool {
    TcpStream::connect((HOST, PORT)).is_ok()
}

fn spawn_backend(root: &PathBuf) -> Result<Child, String> {
    let python = root.join(".venv/bin/python");
    if !python.exists() {
        return Err(format!("找不到 {}", python.display()));
    }
    // 后端日志落在项目 data/ 下，排查问题时看这里
    let log = root.join("data/desktop-backend.log");
    let out = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(&log)
        .map_err(|e| format!("打不开日志 {}: {e}", log.display()))?;
    let err = out.try_clone().map_err(|e| e.to_string())?;
    Command::new(python)
        .arg("server.py")
        .current_dir(root)
        .stdout(Stdio::from(out))
        .stderr(Stdio::from(err))
        .spawn()
        .map_err(|e| e.to_string())
}

fn wait_backend() -> bool {
    let deadline = Instant::now() + STARTUP_TIMEOUT;
    while Instant::now() < deadline {
        if port_open() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(300));
    }
    false
}

/// 先礼后兵：SIGTERM 让 uvicorn 收尾（日记写入中也能落盘），3 秒不退再 SIGKILL。
fn stop_backend(app: &tauri::AppHandle) {
    let Some(state) = app.try_state::<BackendProcess>() else {
        return;
    };
    let Ok(mut guard) = state.0.lock() else {
        return;
    };
    if let Some(mut child) = guard.take() {
        #[cfg(unix)]
        {
            unsafe { libc::kill(child.id() as libc::pid_t, libc::SIGTERM) };
            for _ in 0..30 {
                if matches!(child.try_wait(), Ok(Some(_))) {
                    return;
                }
                std::thread::sleep(Duration::from_millis(100));
            }
        }
        let _ = child.kill();
        let _ = child.wait();
    }
}

fn main() {
    let mut child = None;

    if !port_open() {
        let root = project_root();
        match spawn_backend(&root) {
            Ok(c) => child = Some(c),
            Err(e) => eprintln!("[壳] 后端启动失败: {e}"),
        }
        if child.is_some() && !wait_backend() {
            eprintln!("[壳] 等待后端就绪超时（{}s），窗口仍将打开", STARTUP_TIMEOUT.as_secs());
        }
    } else {
        eprintln!("[壳] 端口 {PORT} 已有服务，直接复用");
    }

    tauri::Builder::default()
        .manage(BackendProcess(Mutex::new(child)))
        .build(tauri::generate_context!())
        .expect("tauri 构建失败")
        .run(|app, event| match event {
            // 后端就绪后才走到这里，此时再亮窗，避免白屏闪烁
            RunEvent::Ready => {
                if let Some(win) = app.get_webview_window("main") {
                    let _ = win.show();
                }
            }
            RunEvent::Exit => stop_backend(app),
            _ => {}
        });
}
