#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{
    fs,
    io::{self, Write},
    path::{Path, PathBuf},
    process::{Child, Command},
    sync::Mutex,
    time::{Duration, Instant},
};
use std::os::windows::process::CommandExt;
use tauri::{Manager, WebviewUrl, WebviewWindowBuilder};

mod caption;

include!(concat!(env!("OUT_DIR"), "/embedded_backend.rs"));

/// Own the Python child and its session directory until the desktop window exits.
struct Backend {
    child: Child,
    _session_dir: tempfile::TempDir,
}

impl Drop for Backend {
    /// Stop the Windows sidecar process tree before releasing its extracted files.
    fn drop(&mut self) {
        if !matches!(self.child.try_wait(), Ok(Some(_))) {
            let pid = self.child.id().to_string();
            let stopped = Command::new("taskkill.exe")
                .args(["/PID", &pid, "/T", "/F"])
                .creation_flags(0x08000000)
                .status()
                .is_ok_and(|status| status.success());

            if !stopped {
                let _ = self.child.kill();
            }
        }
        let _ = self.child.wait();
    }
}

/// Extract the bundled Python executable or locate it beside the two-file launcher.
fn backend_path(session_dir: &Path) -> io::Result<PathBuf> {
    if let Some(payload) = EMBEDDED_BACKEND {
        let path = session_dir.join("SignalDiagnostics.exe");
        let mut file = fs::File::create_new(&path)?;
        file.write_all(payload)?;
        return Ok(path);
    }
    Ok(std::env::current_exe()?.with_file_name("SignalDiagnostics.exe"))
}

/// Launch the Python sidecar, read its loopback port and host the React UI in WebView2.
fn main() {
    tauri::Builder::default().setup(|app| {
        let session_dir = tempfile::Builder::new().prefix("signal-desktop-").tempdir()?;
        let handshake = session_dir.path().join("port");
        let exe = backend_path(session_dir.path())?;
        let child = Command::new(exe).arg("--desktop-sidecar").arg(&handshake).spawn()?;
        let mut backend = Backend { child, _session_dir: session_dir };
        let start = Instant::now();
        let port = loop {
            if let Ok(port) = fs::read_to_string(&handshake).unwrap_or_default().trim().parse::<u16>() {
                break port;
            }
            if backend.child.try_wait()?.is_some() || start.elapsed() > Duration::from_secs(30) {
                return Err("Local diagnostic backend failed to start".into());
            }
            std::thread::sleep(Duration::from_millis(50));
        };
        let url = format!("http://127.0.0.1:{port}/").parse::<tauri::Url>()?;
        let origin = url.origin();
        let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
            .title("Signal · Dashboard").inner_size(1180.0, 800.0)
            .background_color(tauri::window::Color(10,16,25,255))
            .on_document_title_changed(|window, title| {
                if let Some((label, theme)) = title.rsplit_once(" | ") {
                    // WebView2 can normalize consecutive spaces in document titles.
                    let label = label.split_whitespace().collect::<Vec<_>>().join(" ");
                    if label.starts_with("Signal · ") && label.len() <= 80
                        && matches!(theme, "Dark" | "Light" | "OLED") {
                        let _ = window.set_title(&label);
                        caption::apply(&window, theme);
                    }
                }
            })
            .theme(Some(tauri::Theme::Dark)).initialization_script("window.__SIGNAL_NATIVE__ = true;")
            .on_navigation(move |url| url.origin() == origin).build()?;
        caption::apply(&window, "Dark");
        app.manage(Mutex::new(Some(backend)));
        Ok(())
    }).build(tauri::generate_context!()).expect("Failed to initialize Signal")
    .run(|app, event| {
        if let tauri::RunEvent::Exit = event {
            if let Some(state) = app.try_state::<Mutex<Option<Backend>>>() {
                if let Ok(mut child) = state.lock() { child.take(); }
            }
        }
    });
}
