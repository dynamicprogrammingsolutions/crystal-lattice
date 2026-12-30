//! What the window and the tray can ask of the application.
//!
//! Every operation that takes time runs off the main thread. Every
//! operation that changes a workspace is followed by a refresh, which
//! updates the tray and tells the window.

use std::{
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
    thread,
    time::Duration,
};

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager};
use tauri_plugin_autostart::ManagerExt;
use tauri_plugin_clipboard_manager::ClipboardExt;
use tauri_plugin_dialog::DialogExt;
use tauri_plugin_opener::OpenerExt;

use crate::{
    cli::Cli,
    lookup::{self, CliInfo},
    services::{self, InstallRequest, StatusDocument},
    settings::Settings,
    setup::{self, Installed, Progress, Source},
    state::{self, Context, Workspace, WorkspaceState},
    tray::{self, MENU_ADD, MENU_QUIT, MENU_SETTINGS, MENU_SETUP, MENU_SHOW, MENU_SIGN_IN},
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
    /// The sign-in command while it runs, so that it can be stopped.
    pub sign_in: Mutex<Option<Arc<crate::cli::Stream>>>,
    /// The demonstration bridge's address, read once from the tool.
    pub default_bridge: Mutex<Option<String>>,
    /// What the Dock shows on macOS, fixed by the build.
    pub dock: crate::dock::DockIcon,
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
    /// Whether the server registers with the bridge named in the user's
    /// configuration.
    #[serde(default)]
    pub bridge: bool,
    /// The name advertised on this network, when the user chose one.
    #[serde(default)]
    pub bonjour_service_name: Option<String>,
    /// The name at the bridge, when the user chose one.
    #[serde(default)]
    pub bridge_display_name: Option<String>,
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

const NO_CLI: &str =
    "The Crystal Lattice command-line tool was not found. Choose it under Settings, or install it.";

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
                bridge: request.bridge,
                bonjour_service_name: request
                    .bonjour_service_name
                    .filter(|name| !name.trim().is_empty()),
                bridge_display_name: request
                    .bridge_display_name
                    .filter(|name| !name.trim().is_empty()),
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
            other => {
                return Err(format!(
                    "\"{other}\" is not something the service command does."
                ))
            }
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
fn log_path<'a>(
    workspace: &'a Workspace,
    source: Option<&str>,
) -> Result<(&'static str, &'a str), String> {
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
pub fn reveal_log_file(app: AppHandle, name: String, source: Option<String>) -> Result<(), String> {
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

/// Where the mobile application's instructions are published.
const MOBILE_INSTRUCTIONS_URL: &str =
    "https://docs.crystallattice.dev/packages/crystal-lattice-control-mobile/";

/// What the application offers for setting up the command-line tool.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SetupOffer {
    /// The application ships an archive, so installing downloads nothing.
    pub bundled: bool,
}

#[tauri::command]
pub fn setup_offer(app: AppHandle) -> Result<SetupOffer, String> {
    let resources = app
        .path()
        .resource_dir()
        .map_err(|error| error.to_string())?;
    Ok(SetupOffer {
        bundled: setup::bundled_archive(&resources).is_some(),
    })
}

/// Installs the command-line tool into the stable location, and uses it.
///
/// `source` is `bundled` or `download`. What happens is told to the window
/// as `cli-install-progress` while it happens.
#[tauri::command]
pub async fn install_cli(app: AppHandle, source: String) -> Result<ActionOutcome, String> {
    let download = match source.as_str() {
        "bundled" => false,
        "download" => true,
        other => {
            return Err(format!(
                "\"{other}\" is not a place the command-line tool comes from."
            ))
        }
    };
    tauri::async_runtime::spawn_blocking(move || {
        let source = if download {
            Source::Download
        } else {
            let resources = app
                .path()
                .resource_dir()
                .map_err(|error| error.to_string())?;
            Source::Bundled(setup::bundled_archive(&resources).ok_or_else(|| {
                "This installation does not include the command-line tool.".to_string()
            })?)
        };
        let location = setup::Location::detect()?;
        let emitter = app.clone();
        let report = move |progress: Progress| {
            let _ = emitter.emit("cli-install-progress", progress);
        };
        let installed = setup::install(&source, &location, None, &report)?;
        // The tool in use is looked for again: it is now found through the
        // link.
        adopt_tool(&app);
        refresh(&app)?;
        Ok::<ActionOutcome, String>(ActionOutcome {
            ok: true,
            message: installed_message(&installed),
        })
    })
    .await
    .map_err(|error| error.to_string())?
}

/// The words for what an installation left behind.
pub fn installed_message(installed: &Installed) -> String {
    let mut message = format!(
        "Installed the Crystal Lattice command-line tool, version {}, at {}.",
        installed.version,
        installed.launcher.display()
    );
    if let Some(command) = &installed.command {
        let directory = command
            .parent()
            .map(|directory| directory.display().to_string())
            .unwrap_or_default();
        if installed.command_on_path {
            message.push_str(&format!(" The command crystal-lattice is in {directory}."));
        } else {
            message.push_str(&format!(
                " The command crystal-lattice was written to {directory}, which is not on PATH."
            ));
        }
    }
    if installed.beyond_limit > 0 {
        message.push_str(&format!(
            " NOTE: {} of the tool's files lie beyond Windows' limit of {} characters for this \
             account name, and long paths are switched off for this machine, so parts of the \
             tool will not work (the tool's own installer says the same). Switch long paths \
             on for the machine — the registry value LongPathsEnabled = 1 under \
             HKLM\\SYSTEM\\CurrentControlSet\\Control\\FileSystem — or use a shorter \
             account name.",
            installed.beyond_limit,
            setup::WINDOWS_PATH_LIMIT
        ));
    }
    message
}

/// The application's settings, for the window.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AppSettings {
    pub start_at_sign_in: bool,
    /// What a new installation offers before the user has said.
    pub start_at_sign_in_default: bool,
    pub first_run_done: bool,
    pub cli_path: Option<String>,
    /// Whether the Dock shows an icon on macOS.
    pub dock_icon: bool,
    /// Whether the setting decides the Dock icon on this system and in this
    /// build; only then does the window offer it.
    pub dock_icon_follows_setting: bool,
}

#[tauri::command]
pub fn app_settings(app: AppHandle) -> AppSettings {
    let state = app.state::<AppState>();
    let settings = state
        .settings
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .clone();
    AppSettings {
        start_at_sign_in: settings.start_at_sign_in,
        start_at_sign_in_default: crate::start_at_sign_in_default(),
        first_run_done: settings.first_run_done,
        dock_icon: state.dock.shows(&settings),
        dock_icon_follows_setting: state.dock.follows_setting(),
        cli_path: settings.cli_path,
    }
}

/// Shows or hides the Dock icon on macOS and remembers it. Returns whether
/// the Dock shows an icon now.
#[tauri::command]
pub fn set_dock_icon(app: AppHandle, enabled: bool) -> Result<bool, String> {
    let state = app.state::<AppState>();
    {
        let mut settings = state.settings.lock().unwrap_or_else(|e| e.into_inner());
        settings.dock_icon = enabled;
        if let Err(error) = settings.save(&state.data_dir) {
            eprintln!("The settings could not be saved: {error}");
        }
        state.dock.apply(&app, &settings);
    }
    let now = {
        let settings = state.settings.lock().unwrap_or_else(|e| e.into_inner());
        state.dock.shows(&settings)
    };
    if enabled {
        // An application without an icon cannot bring its window forward;
        // now that it has one, the window comes as the user expects.
        show_window(&app);
    }
    Ok(now)
}

/// Switches starting at sign-in on or off and remembers it. Returns whether
/// the system now starts the application at sign-in.
#[tauri::command]
pub async fn set_start_at_sign_in(app: AppHandle, enabled: bool) -> Result<bool, String> {
    tauri::async_runtime::spawn_blocking(move || set_sign_in(&app, enabled))
        .await
        .map_err(|error| error.to_string())?
}

fn set_sign_in(app: &AppHandle, enabled: bool) -> Result<bool, String> {
    let what = if enabled {
        "switched on"
    } else {
        "switched off"
    };
    let manager = app.autolaunch();
    let result = if enabled {
        manager.enable()
    } else {
        manager.disable()
    };
    result.map_err(|error| format!("Starting at sign-in could not be {what}: {error}"))?;
    // What the system says is what is remembered, not what was asked for.
    let now = manager
        .is_enabled()
        .map_err(|error| format!("Starting at sign-in could not be read: {error}"))?;
    {
        let state = app.state::<AppState>();
        let mut settings = state.settings.lock().unwrap_or_else(|e| e.into_inner());
        settings.start_at_sign_in = now;
        if let Err(error) = settings.save(&state.data_dir) {
            eprintln!("The settings could not be saved: {error}");
        }
    }
    refresh(app)?;
    Ok(now)
}

/// Applies the sign-in setting when the application starts. A setting that
/// says on is made true again when the system lost it. Off is never forced on
/// a system the user set by hand.
pub fn apply_start_at_sign_in(app: &AppHandle, settings: &Settings) {
    if !settings.start_at_sign_in {
        return;
    }
    let manager = app.autolaunch();
    match manager.is_enabled() {
        Ok(true) => {}
        Ok(false) => {
            if let Err(error) = manager.enable() {
                eprintln!("The application could not be made to start at sign-in: {error}");
            }
        }
        Err(error) => {
            eprintln!("Whether the application starts at sign-in could not be read: {error}")
        }
    }
}

/// Marks the first run as completed or skipped.
#[tauri::command]
pub fn complete_first_run(app: AppHandle) -> Result<(), String> {
    let state = app.state::<AppState>();
    let mut settings = state.settings.lock().unwrap_or_else(|e| e.into_inner());
    settings.first_run_done = true;
    settings
        .save(&state.data_dir)
        .map_err(|error| format!("The settings could not be saved: {error}"))
}

/// Opens the mobile application's instructions in the default browser. The
/// window passes no address: the application has one page to open.
#[tauri::command]
pub fn open_mobile_instructions(app: AppHandle) -> Result<(), String> {
    app.opener()
        .open_url(MOBILE_INSTRUCTIONS_URL, None::<&str>)
        .map_err(|error| format!("The instructions could not be opened: {error}"))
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
        *state
            .cli_description
            .lock()
            .unwrap_or_else(|e| e.into_inner()) = Some(lookup::description(&cli));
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
        .buttons(MessageDialogButtons::OkCancelCustom(
            ok_label,
            "Cancel".into(),
        ))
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
        MENU_SETTINGS => {
            show_window(app);
            let _ = app.emit("show-settings", ());
        }
        MENU_SETUP => {
            show_window(app);
            let _ = app.emit("show-setup", ());
        }
        MENU_SIGN_IN => {
            let app = app.clone();
            tauri::async_runtime::spawn_blocking(move || {
                let wanted = !app
                    .state::<AppState>()
                    .settings
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .start_at_sign_in;
                if let Err(error) = set_sign_in(&app, wanted) {
                    let _ = app.emit("notice", error);
                    show_window(&app);
                }
            });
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
        "connect" => {
            // The ways to reach the server are shown in the window.
            show_window(app);
            let _ = app.emit("show-connect", name.to_string());
            Ok(ActionOutcome {
                ok: true,
                message: String::new(),
            })
        }
        "reinstall" => {
            // From its own definition, with the tool in use.
            let document = services::reinstall(&cli, name, &services::ReinstallRequest::default())?;
            let outcome: ActionOutcome = services::outcome("reinstall", &document).into();
            refresh(app)?;
            Ok(outcome)
        }
        _ => {
            let verb = match action {
                "start" | "stop" | "restart" => action,
                "remove" => "uninstall",
                other => {
                    return Err(format!(
                        "\"{other}\" is not something the service command does."
                    ))
                }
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
    let start_at_sign_in = app
        .state::<AppState>()
        .settings
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .start_at_sign_in;
    let for_tray = workspaces.clone();
    let handle = app.clone();
    // Menus belong to the main thread.
    let _ = app.run_on_main_thread(move || {
        tray::update(&handle, &for_tray, cli_available, start_at_sign_in)
    });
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
        adopt_tool(&app);
        if let Err(error) = refresh(&app) {
            eprintln!("The workspaces could not be listed: {error}");
        }
    });
}

/// Looks for the command-line tool and makes the one found the tool in use.
pub fn adopt_tool(app: &AppHandle) {
    let settings = app
        .state::<AppState>()
        .settings
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .clone();
    let found = lookup::find(&settings);
    let state = app.state::<AppState>();
    let mut cli = state.cli.lock().unwrap_or_else(|e| e.into_inner());
    let mut problem = state.cli_problem.lock().unwrap_or_else(|e| e.into_inner());
    let mut description = state
        .cli_description
        .lock()
        .unwrap_or_else(|e| e.into_inner());
    // What was found before is not kept when nothing is found now.
    *cli = None;
    *description = None;
    *problem = None;
    match found {
        Some(lookup::Found::Ready(tool)) => {
            *description = Some(lookup::description(&tool));
            *cli = Some(tool);
        }
        Some(other) => *problem = Some(lookup::problem(&other)),
        None => {}
    }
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
                matches!(
                    workspace.state,
                    WorkspaceState::Starting | WorkspaceState::PreparingPlugins
                )
            });
        thread::sleep(if fast {
            Duration::from_secs(2)
        } else {
            Duration::from_secs(30)
        });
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

pub(crate) fn require_cli(app: &AppHandle) -> Result<Cli, String> {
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
pub(crate) async fn in_background<T, F>(app: AppHandle, work: F) -> Result<T, String>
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

#[cfg(test)]
mod tests {
    use super::*;

    fn installed(beyond_limit: usize) -> Installed {
        Installed {
            version: "0.2.7-2".to_string(),
            launcher: PathBuf::from(
                "/home/u/.local/opt/crystal-lattice-cli/current/bin/crystal-lattice",
            ),
            command: None,
            command_on_path: false,
            beyond_limit,
        }
    }

    #[test]
    fn an_installation_whose_files_all_fit_says_nothing_about_the_limit() {
        let message = installed_message(&installed(0));
        assert!(
            message.starts_with("Installed the Crystal Lattice command-line tool, version 0.2.7-2")
        );
        assert!(!message.contains("beyond Windows' limit"), "{message}");
    }

    #[test]
    fn an_installation_with_files_beyond_the_limit_says_how_many_and_the_remedy() {
        let message = installed_message(&installed(133));
        assert!(
            message.contains(
                "NOTE: 133 of the tool's files lie beyond Windows' limit of 260 characters"
            ),
            "{message}"
        );
        assert!(message.contains("LongPathsEnabled"), "{message}");
    }
}
