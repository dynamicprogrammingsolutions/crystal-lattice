//! The bridge of this computer: its address, the sign-in, and the workspaces
//! that use it.
//!
//! The address lives in the user's configuration and nowhere else. The
//! application reads it, sets it, and changes it through the command-line
//! tool, and it holds no address of its own; even the demonstration bridge's
//! address is asked of the tool.

use std::sync::Arc;

use serde::Serialize;
use serde_json::Value;
use tauri::{AppHandle, Emitter, Manager};
use tauri_plugin_opener::OpenerExt;

use crate::{
    cli::{Cli, Stream},
    commands::{in_background, refresh, require_cli, ActionOutcome, AppState},
    services::{self, BridgeOverview},
};

/// What the user is told while signing in.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SignInEvent {
    /// `pending`, `authenticated`, `failed`, `canceled`, or `ended`.
    pub state: String,
    /// Where to finish the sign-in, while it is pending.
    pub url: Option<String>,
    /// The code to enter, when the bridge's provider needs one.
    pub code: Option<String>,
    pub requires_user_code: Option<bool>,
    pub error: Option<String>,
    /// The workspace the sign-in is for, when it is for one only.
    pub workspace: Option<String>,
    /// Whether nothing more will happen.
    pub done: bool,
}

/// The bridge of this computer: whether an address is set, and the sign-in.
#[tauri::command]
pub async fn bridge_overview(app: AppHandle) -> Result<BridgeOverview, String> {
    let done = tauri::async_runtime::spawn_blocking(move || {
        let Some(cli) = app
            .state::<AppState>()
            .cli
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clone()
        else {
            return Ok(BridgeOverview::default());
        };
        overview(&cli)
    })
    .await;
    match done {
        Ok(result) => result,
        Err(error) => Err(error.to_string()),
    }
}

/// Reads the configured address and the sign-in state through the tool.
pub fn overview(cli: &Cli) -> Result<BridgeOverview, String> {
    let Some(file) = services::user_config_path() else {
        return Err(
            "The home directory was not found, so the configuration file is unknown.".into(),
        );
    };
    let address = services::config_get(cli, "application.bridge_url", &file)
        .map_err(|error| error.to_string())?;
    let mut result = overview_from(address, None);
    if result.configured {
        result.sign_in = Some("unknown".into());
        match services::bridge_sign_in_status(cli) {
            Ok(document) => {
                let (sign_in, problem) = sign_in_of(&document);
                result.sign_in = Some(sign_in);
                result.problem = problem;
            }
            Err(error) => {
                result.sign_in = None;
                result.problem = Some(error.to_string());
            }
        }
    }
    Ok(result)
}

/// The overview from an address, and from what `auth status bridge` said.
pub fn overview_from(address: Option<String>, problem: Option<String>) -> BridgeOverview {
    match address {
        Some(url) if !url.trim().is_empty() => BridgeOverview {
            configured: true,
            host: Some(services::bridge_host(&url)),
            url: Some(url),
            sign_in: None,
            problem,
        },
        // An empty value is the tool's way of saying none.
        _ => BridgeOverview {
            configured: false,
            host: None,
            url: None,
            sign_in: None,
            problem,
        },
    }
}

/// The sign-in state and its problem from an `auth status bridge` document.
pub fn sign_in_of(document: &Value) -> (String, Option<String>) {
    let state = document
        .get("auth_status")
        .and_then(|status| status.get("state"))
        .and_then(Value::as_str);
    match state {
        Some(state) => (state.to_string(), None),
        None => (
            "unknown".into(),
            Some(
                document
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("The tool did not say whether this computer is signed in.")
                    .to_string(),
            ),
        ),
    }
}

/// The demonstration bridge's address, asked of the tool; read once.
#[tauri::command]
pub async fn bridge_default_address(app: AppHandle) -> Result<String, String> {
    let done = tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<AppState>();
        if let Some(address) = state
            .default_bridge
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clone()
        {
            return Ok(address);
        }
        let cli = require_cli(&app)?;
        let address = services::default_bridge_address(&cli).map_err(|error| error.to_string())?;
        *state
            .default_bridge
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = Some(address.clone());
        Ok(address)
    })
    .await;
    match done {
        Ok(result) => result,
        Err(error) => Err(error.to_string()),
    }
}

/// Asks the bridge at an address, or the demonstration bridge, whether it
/// answers and how it signs people in. Nothing is set.
#[tauri::command]
pub async fn bridge_check(
    app: AppHandle,
    address: Option<String>,
) -> Result<services::BridgeCheck, String> {
    let address = address.filter(|address| !address.trim().is_empty());
    in_background(app, move |_, cli| {
        services::check_bridge(&cli, address.as_deref()).map_err(|error| error.to_string())
    })
    .await
}

/// Sets the bridge address of this computer in the user's configuration.
#[tauri::command]
pub async fn bridge_set_address(app: AppHandle, address: String) -> Result<BridgeOverview, String> {
    let address = address.trim().to_string();
    // The address is used as the tool would use it, so that a bare host is
    // stored the way the server reads it.
    let normalized = in_background(app.clone(), move |_, cli| {
        let mut args: Vec<&str> = vec!["bridge", "check", "--address-only", "--json"];
        if address.is_empty() {
            args.insert(2, "--default");
        } else {
            args.extend(["--url", &address]);
        }
        let document: Value = cli
            .json(&args, crate::cli::READ_TIMEOUT)
            .map_err(|error| error.to_string())?;
        document
            .get("url")
            .and_then(Value::as_str)
            .map(str::to_string)
            .ok_or_else(|| "The tool did not say the address.".to_string())
    })
    .await?;
    in_background(app, move |_, cli| {
        let Some(file) = services::user_config_path() else {
            return Err(
                "The home directory was not found, so the configuration file is unknown.".into(),
            );
        };
        services::config_set(&cli, "application.bridge_url", &normalized, &file)
            .map_err(|error| error.to_string())?;
        overview(&cli)
    })
    .await
}

/// Removes the bridge address of this computer.
#[tauri::command]
pub async fn bridge_clear_address(app: AppHandle) -> Result<BridgeOverview, String> {
    in_background(app, move |_, cli| {
        let Some(file) = services::user_config_path() else {
            return Err(
                "The home directory was not found, so the configuration file is unknown.".into(),
            );
        };
        services::config_unset(&cli, "application.bridge_url", &file)
            .map_err(|error| error.to_string())?;
        overview(&cli)
    })
    .await
}

/// Starts the bridge sign-in. What happens is told by the `bridge-sign-in`
/// event until it ends.
///
/// Without a folder the sign-in is kept next to the user's configuration,
/// where every workspace on that configuration finds it. With one, it is kept
/// where that workspace's server looks: for the workspace that still asks for
/// a sign-in after the computer is signed in.
#[tauri::command]
pub fn bridge_sign_in(app: AppHandle, folder: Option<String>) -> Result<(), String> {
    let cli = require_cli(&app)?;
    let directory = folder.as_deref().map(std::path::Path::new);
    let stream = Arc::new(
        cli.stream(
            &["auth", "login", "bridge", "--no-open", "--json"],
            directory,
        )
        .map_err(|error| error.to_string())?,
    );
    let state = app.state::<AppState>();
    {
        let mut current = state
            .sign_in
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        // One sign-in at a time; the earlier one is cancelled as Ctrl-C would.
        if let Some(previous) = current.as_ref() {
            previous.interrupt();
        }
        *current = Some(Arc::clone(&stream));
    }
    std::thread::spawn(move || follow(app, stream, folder));
    Ok(())
}

/// Stops the sign-in. The command cancels what it started, and the event says
/// so.
#[tauri::command]
pub fn bridge_cancel_sign_in(app: AppHandle) -> Result<(), String> {
    let state = app.state::<AppState>();
    let current = state
        .sign_in
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    if let Some(stream) = current.as_ref() {
        stream.interrupt();
    }
    Ok(())
}

/// Reads the sign-in command's output until it ends and tells the window.
fn follow(app: AppHandle, stream: Arc<Stream>, workspace: Option<String>) {
    let mut last = SignInEvent::default();
    while let Some(line) = stream.next_line() {
        let Some(event) = event_from_line(&line) else {
            continue;
        };
        last = event.clone();
        let _ = app.emit(
            "bridge-sign-in",
            SignInEvent {
                workspace: workspace.clone(),
                done: false,
                ..event
            },
        );
    }
    let state = app.state::<AppState>();
    let mut current = state
        .sign_in
        .lock()
        .unwrap_or_else(|error| error.into_inner());
    let mine = current
        .as_ref()
        .is_some_and(|kept| Arc::ptr_eq(kept, &stream));
    if mine {
        *current = None;
    }
    drop(current);
    // A command that ended without a word about it did not finish.
    let mut event = SignInEvent {
        workspace: workspace.clone(),
        done: true,
        ..SignInEvent::default()
    };
    match last.state.as_str() {
        "authenticated" => event.state = "authenticated".into(),
        "canceled" => event.state = "canceled".into(),
        "failed" | "expired" => {
            event.state = "failed".into();
            event.error = last.error.clone();
        }
        _ => {
            event.state = "failed".into();
            event.error = Some(format!(
                "The sign-in command ended without a result.{}",
                tail_of_stderr(&stream.stderr())
            ));
        }
    }
    let _ = app.emit("bridge-sign-in", event);
    // A server that was waiting for the sign-in registers by itself; the
    // workspaces say so after a refresh.
    let _ = refresh(&app);
}

/// The end of the command's error output, for a diagnosis.
pub fn tail_of_stderr(text: &str) -> String {
    let tail: Vec<&str> = text.trim_end().lines().rev().take(3).collect();
    if tail.is_empty() {
        return String::new();
    }
    let mut lines: Vec<&str> = tail;
    lines.reverse();
    format!(" ({})", lines.join(" | "))
}

/// What one line of the sign-in command's output means.
pub fn event_from_line(line: &str) -> Option<SignInEvent> {
    let document: Value = serde_json::from_str(line.trim()).ok()?;
    let status = document.get("auth_status")?;
    let state = status.get("state")?.as_str()?.to_string();
    let requires_user_code = status.get("requires_user_code").and_then(Value::as_bool);
    let code = status
        .get("user_code")
        .and_then(Value::as_str)
        .map(str::to_string);
    Some(SignInEvent {
        code: if requires_user_code == Some(false) {
            None
        } else {
            code
        },
        url: status
            .get("verification_url")
            .and_then(Value::as_str)
            .map(str::to_string),
        error: status
            .get("error")
            .and_then(Value::as_str)
            .map(str::to_string),
        requires_user_code,
        state,
        workspace: None,
        done: false,
    })
}

/// Restarts the workspaces that use the bridge, so that they register with
/// the address in use now.
#[tauri::command]
pub async fn restart_bridge_workspaces(app: AppHandle) -> Result<ActionOutcome, String> {
    in_background(app, move |app, cli| {
        let names: Vec<String> = app
            .state::<AppState>()
            .workspaces
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .iter()
            .filter(|workspace| workspace.reach.bridge_enabled)
            .map(|workspace| workspace.name.clone())
            .collect();
        if names.is_empty() {
            return Ok(ActionOutcome {
                ok: true,
                message: "No workspace uses the bridge.".into(),
            });
        }
        let mut failures = Vec::new();
        let mut restarted = 0;
        for name in &names {
            let document = services::control(&cli, "restart", name)?;
            let outcome = services::outcome("restart", &document);
            if outcome.ok {
                restarted += 1;
            } else {
                failures.push(format!("{name}: {}", outcome.message));
            }
        }
        Ok(ActionOutcome {
            ok: failures.is_empty(),
            message: match failures.is_empty() {
                true => format!(
                    "{restarted} workspace{} restarted.",
                    if restarted == 1 { "" } else { "s" }
                ),
                false => failures.join("\n"),
            },
        })
    })
    .await
}

/// Installs a workspace's service again from its own definition, changing
/// what the request names. The server restarts.
#[tauri::command]
pub async fn reinstall_workspace(
    app: AppHandle,
    name: String,
    request: services::ReinstallRequest,
) -> Result<ActionOutcome, String> {
    in_background(app, move |_, cli| {
        let document = services::reinstall(&cli, &name, &request)?;
        Ok(services::outcome("reinstall", &document).into())
    })
    .await
}

/// Opens an address in the default browser: the sign-in's page, or the
/// documentation. Only a web address is opened.
#[tauri::command]
pub fn open_external(app: AppHandle, url: String) -> Result<(), String> {
    if !is_web_address(&url) {
        return Err(format!(
            "This is not a web address and was not opened: {url}"
        ));
    }
    app.opener()
        .open_url(url, None::<&str>)
        .map_err(|error| format!("The address could not be opened: {error}"))
}

/// Whether an address is a web page: what the browser can open.
pub fn is_web_address(url: &str) -> bool {
    matches!(parse_url(url).as_deref(), Some("http" | "https"))
}

/// The scheme of an address, when it has one that is written properly.
pub fn parse_url(url: &str) -> Option<String> {
    let (scheme, rest) = url.split_once("://")?;
    let scheme = scheme.to_ascii_lowercase();
    let valid = !scheme.is_empty()
        && scheme
            .chars()
            .next()
            .is_some_and(|character| character.is_ascii_alphabetic())
        && scheme.chars().all(|character| {
            character.is_ascii_alphanumeric() || matches!(character, '+' | '-' | '.')
        })
        && !rest.is_empty();
    valid.then_some(scheme)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn an_address_makes_a_configured_bridge_with_its_host() {
        let overview = overview_from(
            Some("wss://bridgedemo.crystallattice.dev/ws/websocket".into()),
            None,
        );
        assert!(overview.configured);
        assert_eq!(
            overview.host.as_deref(),
            Some("bridgedemo.crystallattice.dev")
        );
        assert_eq!(overview.sign_in, None);
        assert_eq!(overview_from(None, None), BridgeOverview::default());
        assert_eq!(
            overview_from(Some("  ".into()), None),
            BridgeOverview::default()
        );
    }

    #[test]
    fn the_sign_in_state_is_read_from_the_status_document() {
        let (state, problem) = sign_in_of(&json!({"auth_status": {"state": "authenticated"}}));
        assert_eq!((state.as_str(), problem), ("authenticated", None));
        let (state, problem) =
            sign_in_of(&json!({"status": "error", "error": "command is disabled"}));
        assert_eq!(state, "unknown");
        assert_eq!(problem.as_deref(), Some("command is disabled"));
    }

    #[test]
    fn a_pending_line_carries_the_link_and_the_code_when_one_is_needed() {
        let event = event_from_line(
            r#"{"status": "ok", "auth_status": {"state": "pending", "verification_url": "https://idp.example/x", "user_code": "ABCD-EFGH", "requires_user_code": true}, "display": {}}"#,
        )
        .unwrap();
        assert_eq!(
            (
                event.state.as_str(),
                event.url.as_deref(),
                event.code.as_deref()
            ),
            ("pending", Some("https://idp.example/x"), Some("ABCD-EFGH"))
        );
        let event = event_from_line(
            r#"{"auth_status": {"state": "pending", "verification_url": "https://idp.example/x", "user_code": "ABCD-EFGH", "requires_user_code": false}}"#,
        )
        .unwrap();
        assert_eq!(event.code, None);
        assert_eq!(
            event_from_line("[agent_terminal_app] Using config: x"),
            None
        );
        assert_eq!(event_from_line("{\"status\": \"ok\"}"), None);
    }

    #[test]
    fn a_failed_line_keeps_the_tools_reason() {
        let event =
            event_from_line(r#"{"auth_status": {"state": "failed", "error": "access_denied"}}"#)
                .unwrap();
        assert_eq!(
            (event.state.as_str(), event.error.as_deref()),
            ("failed", Some("access_denied"))
        );
    }

    #[test]
    fn only_web_addresses_are_opened() {
        assert!(is_web_address("https://docs.crystallattice.dev/x"));
        assert!(is_web_address("http://127.0.0.1:8000"));
        assert!(!is_web_address("file:///etc/passwd"));
        assert!(!is_web_address("wss://bridge.example/ws/websocket"));
        assert!(!is_web_address("bridgedemo.crystallattice.dev"));
        // A scheme is read only when it is written like one; which ones are
        // opened is the question above.
        assert_eq!(parse_url("HTTP://example.com").as_deref(), Some("http"));
        assert_eq!(parse_url("file:///etc/passwd").as_deref(), Some("file"));
        assert_eq!(parse_url("bridgedemo.crystallattice.dev"), None);
        assert_eq!(parse_url("https://"), None);
        assert_eq!(parse_url("1https://x"), None);
    }

    #[test]
    fn the_error_tail_is_short() {
        assert_eq!(tail_of_stderr("a\nb\nc\nd\n"), " (b | c | d)");
        assert_eq!(tail_of_stderr(""), "");
    }
}
