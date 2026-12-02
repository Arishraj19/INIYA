#[tauri::command]
fn get_runtime_info() -> serde_json::Value {
    serde_json::json!({
        "shell": "tauri-v2",
        "backend_url": "http://127.0.0.1:8765"
    })
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_runtime_info])
        .run(tauri::generate_context!())
        .expect("error while running INIYA Tauri application");
}
