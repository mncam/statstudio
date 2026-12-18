//! StatStudio — Rust (Tauri) kabuğu.
//!
//! Arayüz (ui/) bir WebView içinde çalışır. İstatistik hesapları ayrı bir Python
//! sürecinde (engine/) yapılır; Rust bu süreci başlatır, yaşam döngüsünü yönetir ve
//! satır-satır JSON protokolüyle istekleri iletir:
//!
//!   ui  --invoke("engine_call")-->  Rust  --stdin JSON-->  Python
//!   ui  <------- JSON yanıt -------  Rust  <--stdout JSON--  Python
//!
//! Dağıtımda Python motoru PyInstaller ile `statengine/` klasörüne derlenir ve
//! uygulama kaynaklarına (resources) gömülür; son kullanıcının Python kurmasına gerek
//! kalmaz. Geliştirmede ise `.venv` / sistem Python'u ile `engine/main.py` çalıştırılır.

use std::io::{BufRead, BufReader, Write};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::Mutex;

use base64::{engine::general_purpose::STANDARD as B64, Engine as _};
use tauri::{AppHandle, Manager};
use tauri_plugin_dialog::DialogExt;

struct EngineProc {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
}

impl Drop for EngineProc {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[derive(Default)]
struct EngineState(Mutex<Option<EngineProc>>);

/// Paketlenmiş motorun yolu: <kaynak klasörü>/statengine/statengine[.exe]
fn bundled_engine(app: &AppHandle) -> Option<PathBuf> {
    let dir = app.path().resource_dir().ok()?;
    let name = format!("statengine{}", std::env::consts::EXE_SUFFIX);
    let p = dir.join("statengine").join(name);
    p.exists().then_some(p)
}

/// Geliştirme modunda kullanılacak Python yorumlayıcısı.
fn dev_python(engine_dir: &PathBuf) -> PathBuf {
    if let Ok(p) = std::env::var("STATSTUDIO_PYTHON") {
        return PathBuf::from(p);
    }
    let root = engine_dir.parent().map(|p| p.to_path_buf()).unwrap_or_default();
    let venv = if cfg!(windows) {
        root.join(".venv").join("Scripts").join("python.exe")
    } else {
        root.join(".venv").join("bin").join("python")
    };
    if venv.exists() {
        return venv;
    }
    PathBuf::from(if cfg!(windows) { "python" } else { "python3" })
}

fn spawn_engine(app: &AppHandle) -> Result<EngineProc, String> {
    let mut cmd = match bundled_engine(app) {
        Some(bin) => Command::new(bin),
        None => {
            let engine_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("engine");
            let mut c = Command::new(dev_python(&engine_dir));
            c.arg(engine_dir.join("main.py"));
            c
        }
    };
    cmd.env("PYTHONIOENCODING", "utf-8")
        .env("PYTHONUTF8", "1")
        .env("MPLBACKEND", "Agg")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }

    let mut child = cmd
        .spawn()
        .map_err(|e| format!("İstatistik motoru başlatılamadı: {e}. Python kurulu mu?"))?;
    let stdin = child.stdin.take().ok_or("stdin alınamadı")?;
    let stdout = BufReader::new(child.stdout.take().ok_or("stdout alınamadı")?);
    let mut proc_ = EngineProc { child, stdin, stdout };

    // Motorun hazır sinyalini bekle: {"ready":true}
    let mut line = String::new();
    proc_
        .stdout
        .read_line(&mut line)
        .map_err(|e| format!("Motor yanıt vermedi: {e}"))?;
    if !line.contains("ready") {
        return Err(format!("Motor beklenmeyen çıktı verdi: {}", line.trim()));
    }
    Ok(proc_)
}

fn roundtrip(p: &mut EngineProc, request: &str) -> Result<String, String> {
    let one_line = request.replace('\n', " ");
    p.stdin
        .write_all(one_line.as_bytes())
        .and_then(|_| p.stdin.write_all(b"\n"))
        .and_then(|_| p.stdin.flush())
        .map_err(|e| format!("Motora yazılamadı: {e}"))?;
    let mut line = String::new();
    let n = p
        .stdout
        .read_line(&mut line)
        .map_err(|e| format!("Motordan okunamadı: {e}"))?;
    if n == 0 {
        return Err("İstatistik motoru beklenmedik şekilde kapandı.".into());
    }
    Ok(line)
}

/// Arayüzden gelen JSON isteğini Python motoruna iletir, JSON yanıtı döndürür.
#[tauri::command]
async fn engine_call(app: AppHandle, request: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || -> Result<String, String> {
        let state = app.state::<EngineState>();
        let mut guard = state.0.lock().map_err(|e| e.to_string())?;
        if guard.is_none() {
            *guard = Some(spawn_engine(&app)?);
        }
        let result = match guard.as_mut() {
            Some(p) => roundtrip(p, &request),
            None => Err("Motor yok".into()),
        };
        if result.is_err() {
            // Bir sonraki istekte motor yeniden başlatılır.
            *guard = None;
        }
        result
    })
    .await
    .map_err(|e| e.to_string())?
}

/// Kaydet iletişim kutusunu açar ve base64 içeriği seçilen dosyaya yazar.
/// Kullanıcı iptal ederse `None` döner.
#[tauri::command]
async fn save_file(app: AppHandle, default_name: String, b64: String) -> Result<Option<String>, String> {
    tauri::async_runtime::spawn_blocking(move || -> Result<Option<String>, String> {
        let bytes = B64.decode(b64.as_bytes()).map_err(|e| e.to_string())?;
        let ext = default_name.rsplit('.').next().unwrap_or("").to_string();
        let mut dialog = app.dialog().file().set_file_name(&default_name);
        if !ext.is_empty() {
            dialog = dialog.add_filter(ext.to_uppercase(), &[ext.as_str()]);
        }
        let Some(fp) = dialog.blocking_save_file() else {
            return Ok(None);
        };
        let path = fp.into_path().map_err(|e| e.to_string())?;
        std::fs::write(&path, bytes).map_err(|e| format!("Dosya yazılamadı: {e}"))?;
        Ok(Some(path.display().to_string()))
    })
    .await
    .map_err(|e| e.to_string())?
}

/// Uygulamanın açabildiği veri dosyası uzantıları.
const DATA_EXTS: &[&str] = &["sav", "zsav", "por", "dta", "csv", "txt", "tsv", "dat", "xlsx", "xlsm", "xls", "json"];

/// (yol, dosya adı, base64 içerik)
fn read_data_file(path: &std::path::Path) -> Result<(String, String, String), String> {
    let ext = path.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase();
    if !DATA_EXTS.contains(&ext.as_str()) {
        return Err(format!("Desteklenmeyen dosya türü: .{ext}"));
    }
    let bytes = std::fs::read(path).map_err(|e| format!("Dosya okunamadı ({}): {e}", path.display()))?;
    let name = path.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
    Ok((path.display().to_string(), name, B64.encode(bytes)))
}

/// Aç iletişim kutusu: seçilen dosyanın yolunu da döndürür (son açılan dosyayı hatırlamak için).
#[tauri::command]
async fn open_file_dialog(app: AppHandle) -> Result<Option<(String, String, String)>, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let Some(fp) = app
            .dialog()
            .file()
            .add_filter("Veri dosyaları", DATA_EXTS)
            .blocking_pick_file()
        else {
            return Ok(None);
        };
        let path = fp.into_path().map_err(|e| e.to_string())?;
        read_data_file(&path).map(Some)
    })
    .await
    .map_err(|e| e.to_string())?
}

/// Son açılan dosyayı yeniden açmak için: verilen yoldaki veri dosyasını okur.
#[tauri::command]
async fn read_file(path: String) -> Result<(String, String, String), String> {
    tauri::async_runtime::spawn_blocking(move || read_data_file(std::path::Path::new(&path)))
        .await
        .map_err(|e| e.to_string())?
}

/// Python motorunu kapatır; bir sonraki istekte yeniden başlatılır (paket değişikliğinden sonra).
#[tauri::command]
async fn engine_restart(app: AppHandle) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<EngineState>();
        let mut guard = state.0.lock().map_err(|e| e.to_string())?;
        guard.take();
        Ok(())
    })
    .await
    .map_err(|e| e.to_string())?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(EngineState::default())
        .invoke_handler(tauri::generate_handler![engine_call, save_file, open_file_dialog, read_file, engine_restart])
        .build(tauri::generate_context!())
        .expect("Tauri uygulaması başlatılamadı")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                // Python sürecini kapat.
                if let Ok(mut g) = app.state::<EngineState>().0.lock() {
                    g.take();
                }
            }
        });
}
