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
pub mod setup;
pub mod state;

mod bridge;
mod commands;
pub mod dock;
pub mod settings;
mod tray;

use std::sync::Mutex;

use tauri::{Manager, WindowEvent};

use commands::AppState;
use settings::Settings;
use tauri_plugin_autostart::MacosLauncher;

/// Whether the application offers to start at sign-in before the user has
/// said. It is one value per build preset: off when the application comes
/// alone, on when it comes with the command-line tool in one installer. A
/// build of that preset sets `CRYSTAL_LATTICE_MANAGE_START_AT_SIGN_IN=on`
/// when the application is compiled.
pub fn start_at_sign_in_default() -> bool {
    option_env!("CRYSTAL_LATTICE_MANAGE_START_AT_SIGN_IN") == Some("on")
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_autostart::init(
            MacosLauncher::LaunchAgent,
            None,
        ))
        .setup(|app| {
            let data_dir = app.path().app_data_dir()?;
            std::fs::create_dir_all(&data_dir)?;
            let settings = Settings::load(&data_dir);
            let dock = dock::DockIcon::from_build().map_err(std::io::Error::other)?;
            dock.apply(app.handle(), &settings);
            let shows_in_dock = dock.shows(&settings);
            commands::apply_start_at_sign_in(app.handle(), &settings);
            app.manage(AppState {
                data_dir,
                settings: Mutex::new(settings),
                cli: Mutex::new(None),
                cli_problem: Mutex::new(None),
                cli_description: Mutex::new(None),
                workspaces: Mutex::new(Vec::new()),
                sign_in: Mutex::new(None),
                default_bridge: Mutex::new(None),
                dock,
            });
            if !shows_in_dock {
                // Without an icon in the Dock the application does not come
                // forward by itself; a window that should be open is opened.
                if let Some(window) = app.get_webview_window("main") {
                    if window.is_visible().unwrap_or(false) {
                        commands::show_window(app.handle());
                    }
                }
            }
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
            commands::setup_offer,
            commands::install_cli,
            commands::app_settings,
            commands::set_start_at_sign_in,
            commands::set_dock_icon,
            commands::complete_first_run,
            commands::open_mobile_instructions,
            bridge::reinstall_workspace,
            bridge::open_external,
            bridge::bridge_overview,
            bridge::bridge_default_address,
            bridge::bridge_check,
            bridge::bridge_set_address,
            bridge::bridge_clear_address,
            bridge::bridge_sign_in,
            bridge::bridge_cancel_sign_in,
            bridge::restart_bridge_workspaces,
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
        .run(|app, event| {
            // The Dock icon was clicked (macOS).
            #[cfg(target_os = "macos")]
            if let tauri::RunEvent::Reopen {
                has_visible_windows,
                ..
            } = event
            {
                match app.state::<AppState>().dock {
                    dock::DockIcon::Desktop { bundle_id } => {
                        if let Err(error) = dock::open_desktop(bundle_id) {
                            eprintln!("{error}");
                        }
                    }
                    dock::DockIcon::Setting => {
                        if !has_visible_windows {
                            commands::show_window(app);
                        }
                    }
                }
            }
            #[cfg(not(target_os = "macos"))]
            let _ = (app, event);
        });
}
