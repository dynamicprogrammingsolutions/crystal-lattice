//! Crystal Lattice Manage.
//!
//! A tray application that keeps each workspace's server running as a service
//! of the operating system. It never runs a server itself: every server
//! operation is a `crystal-lattice service` command, run through the
//! command-line tool's launcher.

// The library is also read by the integration test in `tests/`.
pub mod cli;
pub mod lookup;
pub mod services;
pub mod state;

mod commands;
mod settings;
mod tray;

use std::sync::Mutex;

use tauri::{Manager, WindowEvent};

use commands::AppState;
use settings::Settings;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .setup(|app| {
            let data_dir = app.path().app_data_dir()?;
            std::fs::create_dir_all(&data_dir)?;
            let settings = Settings::load(&data_dir);
            app.manage(AppState {
                data_dir,
                settings: Mutex::new(settings),
                cli: Mutex::new(None),
                cli_problem: Mutex::new(None),
                cli_description: Mutex::new(None),
                workspaces: Mutex::new(Vec::new()),
            });
            tray::install(app.handle())?;
            commands::spawn_startup(app.handle().clone());
            commands::spawn_refresh_loop(app.handle().clone());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::list_workspaces,
            commands::install_workspace,
            commands::service_action,
            commands::read_log,
            commands::reveal_log_file,
            commands::set_log_level,
            commands::copy_text,
            commands::cli_info,
            commands::choose_cli,
            commands::pick_folder,
            commands::confirm,
        ])
        .on_window_event(|window, event| {
            // Closing the window hides it. The application stays in the tray,
            // and workspace servers are not affected either way.
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .build(tauri::generate_context!())
        .expect("Crystal Lattice Manage could not start")
        .run(|_app, _event| {});
}
