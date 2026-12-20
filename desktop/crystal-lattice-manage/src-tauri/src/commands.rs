//! What the window and the tray can ask of the application.
//!
//! Every operation that takes time runs off the main thread. Every
//! operation that changes a workspace is followed by a refresh, which
//! updates the tray and tells the window.

use std::{
    path::{Path, PathBuf},
    sync::Mutex,
    thread,
    time::Duration,
};

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager};
use tauri_plugin_clipboard_manager::ClipboardExt;
use tauri_plugin_dialog::DialogExt;
use tauri_plugin_opener::OpenerExt;

use crate::{
    cli::Cli,
    tray::{MENU_ADD, MENU_QUIT, MENU_SHOW},
    lookup::{self, CliInfo},
    services::{self, InstallRequest, StatusDocument},
    settings::Settings,
    state::{self, Context, Workspace, WorkspaceState},
    tray,
};

/// What the commands and the tray share.
pub struct AppState {
    pub data_dir: PathBuf,
    pub settings: Mutex<Settings>,
    /// The command-line tool in use.
    pub cli: Mutex<Option<Cli>>,
    /// Why none is in use, when one was found that cannot be used.
    pub cli_problem: Mutex<Option<String>>,
    /// What the tool in use says about itself, read once.
    pub cli_description: Mutex<Option<lookup::Description>>,
    /// The workspaces as last listed.
    pub workspaces: Mutex<Vec<Workspace>>,
}

/// A workspace the user is adding.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct InstallWorkspaceRequest {
    pub folder: String,
    pub name: Option<String>,
    pub port: Option<u16>,
    pub network: bool,
    pub bonjour: bool,
}

/// The outcome of one operation, in the words of the service command.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ActionOutcome {
    pub ok: bool,
    pub message: String,
}

impl From<services::Outcome> for ActionOutcome {
    fn from(outcome: services::Outcome) -> Self {
        ActionOutcome {
            ok: outcome.ok,
            message: outcome.message,
        }
    }
}

const NO_CLI: &str = "The Crystal Lattice command-line tool was not found. Choose it under Settings, or install it.";

#[tauri::command]
pub async fn list_workspaces(app: AppHandle) -> Result<Vec<Workspace>, String> {
    let listed = tauri::async_runtime::spawn_blocking(move || snapshot(&app)).await;
    match listed {
        Ok(workspaces) => workspaces,
        Err(error) => Err(error.to_string()),
    }
}

#[tauri::command]
pub async fn install_workspace(
    app: AppHandle,
    request: InstallWorkspaceRequest,
) -> Result<ActionOutcome, String> {
    in_background(app, move |_app, cli| {
        let document = services::install(
            &cli,
            &InstallRequest {
                project_dir: request.folder,
                name: request.name,
                port: request.port,
                network: request.network,
                bonjour: request.bonjour,
            },
        )?;
        Ok(services::outcome("install", &document).into())
    })
    .await
}

#[tauri::command]
pub async fn service_action(
    app: AppHandle,
    name: String,
    action: String,
) -> Result<ActionOutcome, String> {
    in_background(app, move |_app, cli| {
        let verb = match action.as_str() {
            "start" | "stop" | "restart" => action.as_str(),
            "remove" => "uninstall",
            other => return Err(format!("\"{other}\" is not something the service command does.")),
        };
        let document = services::control(&cli, verb, &name)?;
        Ok(services::outcome(verb, &document).into())
    })
    .await
}

/// The application log of a workspace, as opposed to its service log, which
/// is what `read_log` shows by default.
pub const APPLICATION_LOG: &str = "application";

/// The path of a workspace's log: the service log, what the person would
/// have seen, or the application log, what diagnosis needs.
fn log_path<'a>(workspace: &'a Workspace, source: Option<&str>) -> Result<(&'static str, &'a str), String> {
    let (label, path, missing) = match source {
        Some(APPLICATION_LOG) => (
            "application log",
            workspace.application_log_file.as_deref(),
            format!("{} writes no application log.", workspace.name),
        ),
        _ => (
            "service log",
            workspace.log_file.as_deref(),
            format!("There is no service log for {} yet.", workspace.name),
        ),
    };
    path.map(|path| (label, path)).ok_or(missing)
}

#[tauri::command]
pub fn read_log(
    app: AppHandle,
    name: String,
    lines: usize,
    source: Option<String>,
) -> Result<String, String> {
    let workspace = find_workspace(&app, &name)?;
    let (label, path) = log_path(&workspace, source.as_deref())?;
    services::read_log_tail(Path::new(path), lines.clamp(1, 5000))
        .map_err(|error| format!("The {label} of {name} could not be read: {error}"))
}

#[tauri::command]
pub fn reveal_log_file(
    app: AppHandle,
    name: String,
    source: Option<String>,
) -> Result<(), String> {
    let workspace = find_workspace(&app, &name)?;
    let (label, path) = log_path(&workspace, source.as_deref())?;
    app.opener()
        .reveal_item_in_dir(Path::new(path))
        .map_err(|error| format!("The {label} of {name} could not be shown: {error}"))
}

/// Sets the log level of a workspace; `None` is the server's own default.
/// The outcome's words are the service command's: it says that a restart
/// applies the level.
#[tauri::command]
pub async fn set_log_level(
    app: AppHandle,
    name: String,
    level: Option<String>,
) -> Result<ActionOutcome, String> {
    in_background(app, move |_app, cli| {
        let document = services::set_log_level(&cli, &name, level.as_deref())?;
        Ok(services::outcome("set-log-level", &document).into())
    })
    .await
}

#[tauri::command]
pub fn copy_text(app: AppHandle, text: String) -> Result<(), String> {
    app.clipboard()
        .write_text(text)
        .map_err(|error| format!("The address could not be copied: {error}"))
}

#[tauri::command]
pub fn cli_info(app: AppHandle) -> CliInfo {
    let state = app.state::<AppState>();
    let cli = state.cli.lock().unwrap_or_else(|e| e.into_inner());
    let description = state
        .cli_description
        .lock()
        .unwrap_or_else(|e| e.into_inner());
    let problem = state.cli_problem.lock().unwrap_or_else(|e| e.into_inner());
    lookup::info(cli.as_ref(), description.as_ref(), problem.as_deref())
}

/// Lets the user choose the command-line tool.
#[tauri::command(async)]
pub fn choose_cli(app: AppHandle) -> Result<CliInfo, String> {
    let Some(picked) = app
        .dialog()
        .file()
        .add_filter("Crystal Lattice launcher", &["cmd", "bat", "exe"])
        .add_filter("All files", &["*"])
        .blocking_pick_file()
    else {
        // Nothing was chosen; the tool in use stays as it is.
        return Ok(cli_info(app));
    };
    let path = picked.into_path().map_err(|error| error.to_string())?;
    let Some(cli) = lookup::accept(&Cli::new(&path)) else {
        return Err(format!(
            "{} did not answer as the Crystal Lattice command-line tool with a `service` command.",
            path.display()
        ));
    };
    {
        let state = app.state::<AppState>();
        *state.cli_description.lock().unwrap_or_else(|e| e.into_inner()) =
            Some(lookup::description(&cli));
        *state.cli.lock().unwrap_or_else(|e| e.into_inner()) = Some(cli);
        *state.cli_problem.lock().unwrap_or_else(|e| e.into_inner()) = None;
        let mut settings = state.settings.lock().unwrap_or_else(|e| e.into_inner());
        settings.cli_path = Some(path.to_string_lossy().into_owned());
        if let Err(error) = settings.save(&state.data_dir) {
            eprintln!("The settings could not be saved: {error}");
        }
    }
    refresh(&app)?;
    Ok(cli_info(app))
}

#[tauri::command(async)]
pub fn pick_folder(app: AppHandle) -> Option<String> {
    app.dialog()
        .file()
        .blocking_pick_folder()
        .and_then(|folder| folder.into_path().ok())
        .map(|path| path.to_string_lossy().into_owned())
}

/// Asks the user to confirm something. The words on the buttons are given,
/// because the window knows what it is asking.
#[tauri::command(async)]
pub fn confirm(app: AppHandle, title: String, message: String, ok_label: String) -> bool {
    use tauri_plugin_dialog::{MessageDialogButtons, MessageDialogKind};

    app.dialog()
        .message(message)
        .title(title)
        .kind(MessageDialogKind::Warning)
        .buttons(MessageDialogButtons::OkCancelCustom(ok_label, "Cancel".into()))
        .blocking_show()
}

/// What the tray's menu asked for.
pub fn menu_event(app: &AppHandle, id: &str) {
    match id {
        MENU_SHOW => show_window(app),
        MENU_ADD => {
            show_window(app);
            let _ = app.emit("show-add", ());
        }
        MENU_QUIT => app.exit(0),
        _ => {
            if let Some((name, action)) = tray::parse_item_id(id) {
                let name = name.to_string();
                let action = action.to_string();
                let app = app.clone();
                tauri::async_runtime::spawn_blocking(move || {
                    if let Err(error) = run_action(&app, &name, &action) {
                        // A failure is not left in a menu nobody sees: the
                        // window opens and shows the message.
                        let _ = app.emit("notice", error);
                        show_window(&app);
                    }
                });
            }
        }
    }
}

/// Runs one action from the tray.
fn run_action(app: &AppHandle, name: &str, action: &str) -> Result<ActionOutcome, String> {
    let cli = require_cli(app)?;
    match action {
        "copy_address" => {
            let address = app
                .state::<AppState>()
                .workspaces
                .lock()
                .unwrap_or_else(|e| e.into_inner())
                .iter()
                .find(|workspace| workspace.name == name)
                .and_then(|workspace| workspace.address.clone())
                .ok_or_else(|| format!("{name} has no address to copy."))?;
            app.clipboard()
                .write_text(address)
                .map_err(|error| format!("The address could not be copied: {error}"))?;
            Ok(ActionOutcome {
                ok: true,
                message: String::new(),
            })
        }
        "logs" => {
            // The log is shown in the window, which is opened by the caller.
            show_window(app);
            let _ = app.emit("show-log", name.to_string());
            Ok(ActionOutcome {
                ok: true,
                message: String::new(),
            })
        }
        _ => {
            let verb = match action {
                "start" | "stop" | "restart" => action,
                "remove" => "uninstall",
                other => return Err(format!("\"{other}\" is not something the service command does.")),
            };
            let document = services::control(&cli, verb, name)?;
            let outcome: ActionOutcome = services::outcome(verb, &document).into();
            refresh(app)?;
            Ok(outcome)
        }
    }
}

/// Lists the workspaces, stores them, updates the tray, and tells the window.
pub fn refresh(app: &AppHandle) -> Result<(), String> {
    let workspaces = snapshot(app)?;
    let cli_available = app
        .state::<AppState>()
        .cli
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .is_some();
    let for_tray = workspaces.clone();
    let handle = app.clone();
    // Menus belong to the main thread.
    let _ = app.run_on_main_thread(move || tray::update(&handle, &for_tray, cli_available));
    let _ = app.emit("workspaces-changed", ());
    Ok(())
}

/// Lists the workspaces through the command-line tool and stores them.
pub fn snapshot(app: &AppHandle) -> Result<Vec<Workspace>, String> {
    let state = app.state::<AppState>();
    let cli = state.cli.lock().unwrap_or_else(|e| e.into_inner()).clone();
    let workspaces = match &cli {
        None => Vec::new(),
        Some(cli) => services::list(cli)
            .map_err(|error| error.to_string())?
            .iter()
            .map(|status: &StatusDocument| {
                state::from_status(
                    status,
                    &Context {
                        cli_available: true,
                        folder_exists: Path::new(status.project_dir.as_deref().unwrap_or_default())
                            .exists(),
                    },
                )
            })
            .collect(),
    };
    *state.workspaces.lock().unwrap_or_else(|e| e.into_inner()) = workspaces.clone();
    Ok(workspaces)
}

/// Looks for the command-line tool and then lists the workspaces, off the
/// main thread: asking a tool what it is takes a moment, and the window
/// should open first.
pub fn spawn_startup(app: AppHandle) {
    std::thread::spawn(move || {
        let settings = app
            .state::<AppState>()
            .settings
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .clone();
        let found = lookup::find(&settings);
        {
            let state = app.state::<AppState>();
            let mut cli = state.cli.lock().unwrap_or_else(|e| e.into_inner());
            let mut problem = state.cli_problem.lock().unwrap_or_else(|e| e.into_inner());
            let mut description = state
                .cli_description
                .lock()
                .unwrap_or_else(|e| e.into_inner());
            match found {
                Some(lookup::Found::Ready(tool)) => {
                    *description = Some(lookup::description(&tool));
                    *cli = Some(tool);
                    *problem = None;
                }
                Some(other) => *problem = Some(lookup::problem(&other)),
                None => {}
            }
        }
        if let Err(error) = refresh(&app) {
            eprintln!("The workspaces could not be listed: {error}");
        }
    });
}

/// Starts the thread that keeps the tray and the window current.
///
/// While a workspace is preparing plugins or starting, the list is read every
/// two seconds; otherwise every thirty.
pub fn spawn_refresh_loop(app: AppHandle) {
    thread::spawn(move || loop {
        let fast = app
            .state::<AppState>()
            .workspaces
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .iter()
            .any(|workspace| {
                matches!(workspace.state, WorkspaceState::Starting | WorkspaceState::PreparingPlugins)
            });
        thread::sleep(if fast { Duration::from_secs(2) } else { Duration::from_secs(30) });
        if let Err(error) = refresh(&app) {
            eprintln!("The workspaces could not be listed: {error}");
        }
    });
}

/// Brings the window to the front.
pub fn show_window(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.show();
        let _ = window.unminimize();
        let _ = window.set_focus();
    }
}

fn require_cli(app: &AppHandle) -> Result<Cli, String> {
    app.state::<AppState>()
        .cli
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .clone()
        .ok_or_else(|| NO_CLI.to_string())
}

fn find_workspace(app: &AppHandle, name: &str) -> Result<Workspace, String> {
    app.state::<AppState>()
        .workspaces
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .iter()
        .find(|workspace| workspace.name == name)
        .cloned()
        .ok_or_else(|| format!("There is no workspace named {name}."))
}

/// Runs work that needs the command-line tool, off the main thread, and
/// refreshes afterwards when the work changed something.
async fn in_background<T, F>(app: AppHandle, work: F) -> Result<T, String>
where
    T: Send + 'static,
    F: FnOnce(&AppHandle, Cli) -> Result<T, String> + Send + 'static,
{
    let done = tauri::async_runtime::spawn_blocking(move || {
        let cli = require_cli(&app)?;
        let result = work(&app, cli)?;
        refresh(&app)?;
        Ok(result)
    })
    .await;
    match done {
        Ok(result) => result,
        Err(error) => Err(error.to_string()),
    }
}
