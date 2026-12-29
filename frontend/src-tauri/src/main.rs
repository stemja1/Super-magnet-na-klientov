#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{
    io::{BufRead, BufReader},
    os::windows::process::CommandExt,
    process::{Child, Command, Stdio},
    thread,
    time::Duration,
};
use tauri::{Manager, WebviewWindowBuilder, WebviewUrl};

struct Server(Child);

impl Drop for Server {
    fn drop(&mut self) {
        drop(self.0.stdin.take());
        for _ in 0..60 {
            if let Ok(Some(_)) = self.0.try_wait() {
                return;
            }
            thread::sleep(Duration::from_millis(100));
        }
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

use super_magnet::endpoint;

fn main() {
    let result = tauri::Builder::default()
        .setup(move |app| {
            let path = app.path().resource_dir()?.join("server/server.exe");
            let mut child = Server(Command::new(&path)
                .current_dir(path.parent().unwrap())
                .creation_flags(0x08000000)
                .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?);
            let stdout = child.0.stdout.take().unwrap();
            let (tx, rx) = std::sync::mpsc::channel();
            thread::spawn(move || {
                for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                    if let Some(url) = endpoint(&line) {
                        let _ = tx.send(url.to_string());
                    }
                }
            });
            let url = rx.recv_timeout(Duration::from_secs(120))?;
            let script = format!("if (location.hostname==='tauri.localhost') window.__SMK_API__='{}';", url);
            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .use_https_scheme(true)
                .initialization_script(script)
                .title("Super magnet na klientov")
                .inner_size(1180.0, 820.0)
                .min_inner_size(640.0, 480.0)
                .build()?;
            app.manage(std::sync::Mutex::new(Some(child)));
            Ok(())
        })
        .build(tauri::generate_context!());
    match result {
        Ok(app) => app.run(|handle, event| {
            if let tauri::RunEvent::Exit = event {
                handle.state::<std::sync::Mutex<Option<Server>>>().lock().unwrap().take();
            }
        }),
        Err(_) => {
            use windows_sys::Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONERROR};
            let title = windows_sys::core::w!("Super magnet");
            let message = windows_sys::core::w!("Spustenie zlyhalo. Skontrolujte, či aplikácia už nebeží a či sú dostupné údaje a model.");
            // Both strings are static, null-terminated UTF-16. No window exists yet.
            unsafe { MessageBoxW(std::ptr::null_mut(), message, title, MB_ICONERROR); }
        }
    }
}
