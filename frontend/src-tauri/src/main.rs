#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{
    io::{BufRead, BufReader},
    os::windows::process::CommandExt,
    process::{Child, Command, Stdio},
    thread,
    time::Duration,
};
use tauri::{Manager, WindowBuilder, WindowUrl};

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

fn endpoint(line: &str) -> Option<&str> {
    let url = line.trim().strip_prefix("READY ")?;
    let (port, secret) = url.strip_prefix("http://127.0.0.1:")?.split_once('/')?;
    if port.parse::<u16>().ok()? == 0 || secret.len() != 64 || !secret.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    Some(url)
}

fn main() {
    let result = tauri::Builder::default()
        .setup(move |app| {
            let path = app.path_resolver().resolve_resource("server/server.exe").ok_or("Chýba server")?;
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
            WindowBuilder::new(app, "main", WindowUrl::App("index.html".into()))
                .initialization_script(&script)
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
        Err(_) => tauri::api::dialog::blocking::message(None::<&tauri::Window>, "Super magnet", "Spustenie zlyhalo. Skontrolujte, či aplikácia už nebeží a či sú dostupné údaje a model."),
    }
}

#[cfg(test)]
mod tests {
    use super::endpoint;
    #[test]
    fn accept_only_local_endpoint() {
        let line = format!("READY http://127.0.0.1:1234/{}", "a".repeat(64));
        assert!(endpoint(&line).is_some());
        assert!(endpoint(&line.replace("127.0.0.1", "example.org")).is_none());
        assert!(endpoint(&(line + "'")).is_none());
    }
}
