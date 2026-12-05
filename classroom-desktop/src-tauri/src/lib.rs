use keyring::{Entry, Error as KeyringError};

const KEYRING_SERVICE: &str = "com.classnotice.classroom";

#[tauri::command]
fn save_secret(account: String, secret: String) -> Result<(), String> {
    let entry = Entry::new(KEYRING_SERVICE, &account).map_err(|error| error.to_string())?;
    entry
        .set_password(&secret)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn load_secret(account: String) -> Result<Option<String>, String> {
    let entry = Entry::new(KEYRING_SERVICE, &account).map_err(|error| error.to_string())?;
    match entry.get_password() {
        Ok(secret) => Ok(Some(secret)),
        Err(KeyringError::NoEntry) => Ok(None),
        Err(error) => Err(error.to_string()),
    }
}

#[tauri::command]
fn delete_secret(account: String) -> Result<(), String> {
    let entry = Entry::new(KEYRING_SERVICE, &account).map_err(|error| error.to_string())?;
    match entry.delete_credential() {
        Ok(()) | Err(KeyringError::NoEntry) => Ok(()),
        Err(error) => Err(error.to_string()),
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_sql::Builder::default().build())
        .invoke_handler(tauri::generate_handler![
            save_secret,
            load_secret,
            delete_secret
        ])
        .run(tauri::generate_context!())
        .expect("error while running the Class Notice classroom app");
}
