//! The state of a workspace as the application shows it.
//!
//! The application adds no state of its own: every state here corresponds to
//! a state or a condition that `crystal-lattice service status` reports, and
//! they always agree.

use serde::Serialize;

use crate::services::StatusDocument;

/// What a workspace is doing. Serialized for the window in snake case.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum WorkspaceState {
    PreparingPlugins,
    Starting,
    Running,
    NotAnswering,
    Stopped,
    Failed,
    NeedsAttention,
}

/// One workspace, as the tray and the window show it.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Workspace {
    /// The name of the workspace's service.
    pub name: String,
    pub folder: String,
    pub state: WorkspaceState,
    /// The state in words.
    pub text: String,
    /// `http://127.0.0.1:<port>` when the server runs on this computer.
    pub address: Option<String>,
    /// What the user can do, in the order the application offers them.
    pub actions: Vec<&'static str>,
    pub log_file: Option<String>,
    /// The service's own log level, when it has one.
    pub log_level: Option<String>,
    /// Where the server writes its application log, when it writes one.
    pub application_log_file: Option<String>,
}

/// Conditions the application can see and the service command does not
/// report.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Context {
    /// Whether a command-line tool was found.
    pub cli_available: bool,
    /// Whether the workspace's folder still exists.
    pub folder_exists: bool,
}

const NO_CLI: &str = "The Crystal Lattice command-line tool was not found";

/// Builds what the application shows from one status document.
pub fn from_status(status: &StatusDocument, context: &Context) -> Workspace {
    let address = status.port.map(|port| format!("http://127.0.0.1:{port}"));
    let folder = status.project_dir.clone().unwrap_or_default();
    let (state, text) = if !context.cli_available {
        (WorkspaceState::NeedsAttention, NO_CLI.to_string())
    } else if !context.folder_exists {
        (
            WorkspaceState::NeedsAttention,
            format!("The folder of this workspace no longer exists: {folder}"),
        )
    } else if status.runtime_missing == Some(true) {
        (
            WorkspaceState::NeedsAttention,
            "The command-line tool this workspace was installed with is gone; \
             install the service again"
                .to_string(),
        )
    } else if status.healthy == Some(true) {
        (
            WorkspaceState::Running,
            format!(
                "Running on {}",
                address.clone().unwrap_or_else(|| "an unknown address".to_string())
            ),
        )
    } else if status.startup_phase.as_deref() == Some("preparing_plugins") {
        // The server says which plugin it is preparing, and whether it is
        // installing it. The words are the service command's.
        (
            WorkspaceState::PreparingPlugins,
            capitalize(status.startup_detail.as_deref().unwrap_or("preparing plugins")),
        )
    } else {
        match status.state.as_str() {
            "starting" => (WorkspaceState::Starting, "Starting…".to_string()),
            "degraded" => (
                WorkspaceState::NotAnswering,
                "Not answering; see the log".to_string(),
            ),
            "failed" => (
                WorkspaceState::Failed,
                format!(
                    "Failed (exit status {}); see the log",
                    status.last_exit_status.unwrap_or(0)
                ),
            ),
            _ => (WorkspaceState::Stopped, "Stopped".to_string()),
        }
    };
    Workspace {
        name: status.name.clone(),
        folder,
        state,
        text,
        address: address.clone(),
        actions: actions_for(state),
        log_file: status.log_file.clone(),
        log_level: status.log_level.clone(),
        application_log_file: status.application_log_file.clone(),
    }
}

/// The first letter in upper case: the service command's details start a
/// sentence.
fn capitalize(text: &str) -> String {
    let mut characters = text.chars();
    match characters.next() {
        Some(first) => first.to_uppercase().collect::<String>() + characters.as_str(),
        None => String::new(),
    }
}

/// The actions that apply in a state.
pub fn actions_for(state: WorkspaceState) -> Vec<&'static str> {
    match state {
        // A long start must not lock the user out: it can be stopped or
        // restarted, and its log shows what it is doing.
        WorkspaceState::PreparingPlugins => vec!["stop", "restart", "logs"],
        WorkspaceState::Starting | WorkspaceState::NotAnswering => vec!["stop", "restart", "logs"],
        WorkspaceState::Running => vec!["stop", "restart", "copy_address", "logs"],
        WorkspaceState::Stopped | WorkspaceState::Failed => vec!["start", "restart", "logs"],
        WorkspaceState::NeedsAttention => vec!["logs", "remove"],
    }
}

/// The icon's tooltip: the application's name, and how many workspaces need
/// attention when any does.
pub fn tooltip(workspaces: &[Workspace]) -> String {
    let attention = workspaces
        .iter()
        .filter(|workspace| workspace.state == WorkspaceState::NeedsAttention)
        .count();
    if attention == 0 {
        "Crystal Lattice Manage".to_string()
    } else {
        format!(
            "Crystal Lattice Manage: {attention} need{} attention",
            if attention == 1 { "s" } else { "" }
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn document(value: serde_json::Value) -> StatusDocument {
        serde_json::from_value(value).unwrap()
    }

    fn starting(value: &mut serde_json::Value, phase: &str) {
        value["state"] = "starting".into();
        value["healthy"] = false.into();
        value["backend_running"] = true.into();
        value["startup_phase"] = phase.into();
    }

    fn ok() -> Context {
        Context {
            cli_available: true,
            folder_exists: true,
        }
    }

    fn base() -> serde_json::Value {
        serde_json::json!({
            "name": "iocharts",
            "state": "stopped",
            "detail": null,
            "port": 8123,
            "project_dir": "/Users/me/Dev/iocharts",
            "healthy": false,
            "backend_installed": false,
            "backend_running": false,
            "last_exit_status": null,
            "log_file": "/Users/me/.crystal/services/iocharts/service.log",
            "success": true
        })
    }

    #[test]
    fn a_healthy_server_is_running_with_its_address() {
        let mut value = base();
        value["state"] = "running".into();
        value["healthy"] = true.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Running);
        assert_eq!(workspace.text, "Running on http://127.0.0.1:8123");
        assert_eq!(workspace.address.as_deref(), Some("http://127.0.0.1:8123"));
        assert_eq!(workspace.actions, vec!["stop", "restart", "copy_address", "logs"]);
        assert_eq!(workspace.folder, "/Users/me/Dev/iocharts");
        assert_eq!(workspace.log_file.as_deref(), Some("/Users/me/.crystal/services/iocharts/service.log"));
    }

    #[test]
    fn a_server_preparing_its_plugins_says_which_one_and_what_it_does() {
        let mut value = base();
        starting(&mut value, "preparing_plugins");
        value["startup_detail"] = "preparing plugins: /dev/tools (3 of 12)".into();
        value["startup_index"] = 3.into();
        value["startup_total"] = 12.into();
        value["log_level"] = "DEBUG".into();
        value["application_log_file"] = "/Users/me/Dev/iocharts/.crystal/crystal.log".into();
        let workspace = from_status(&document(value.clone()), &ok());
        assert_eq!(workspace.state, WorkspaceState::PreparingPlugins);
        assert_eq!(workspace.text, "Preparing plugins: /dev/tools (3 of 12)");
        assert_eq!(workspace.actions, vec!["stop", "restart", "logs"]);
        assert_eq!(workspace.log_level.as_deref(), Some("DEBUG"));
        assert_eq!(
            workspace.application_log_file.as_deref(),
            Some("/Users/me/Dev/iocharts/.crystal/crystal.log")
        );
        value["startup_detail"] = "installing plugin: git+https://example.com/x (4 of 12)".into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::PreparingPlugins);
        assert_eq!(workspace.text, "Installing plugin: git+https://example.com/x (4 of 12)");
    }

    #[test]
    fn a_server_in_the_starting_phase_with_a_record_is_starting() {
        let mut value = base();
        starting(&mut value, "starting");
        value["startup_detail"] = "starting; health check pending".into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Starting);
        assert_eq!(workspace.text, "Starting…");
    }

    #[test]
    fn a_running_server_with_a_leftover_record_is_running() {
        let mut value = base();
        starting(&mut value, "preparing_plugins");
        value["healthy"] = true.into();
        value["state"] = "running".into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Running);
    }

    #[test]
    fn a_server_that_has_not_answered_yet_is_starting() {
        let mut value = base();
        value["state"] = "starting".into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Starting);
        assert_eq!(workspace.text, "Starting…");
        assert_eq!(workspace.actions, vec!["stop", "restart", "logs"]);
    }

    #[test]
    fn a_server_that_does_not_answer_is_not_answering() {
        let mut value = base();
        value["state"] = "degraded".into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::NotAnswering);
        assert_eq!(workspace.text, "Not answering; see the log");
    }

    #[test]
    fn a_stopped_service_is_stopped_and_can_be_started() {
        let workspace = from_status(&document(base()), &ok());
        assert_eq!(workspace.state, WorkspaceState::Stopped);
        assert_eq!(workspace.text, "Stopped");
        assert_eq!(workspace.actions, vec!["start", "restart", "logs"]);
    }

    #[test]
    fn a_failed_server_names_its_exit_status() {
        let mut value = base();
        value["state"] = "failed".into();
        value["last_exit_status"] = 3.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Failed);
        assert_eq!(workspace.text, "Failed (exit status 3); see the log");
        assert_eq!(workspace.actions, vec!["start", "restart", "logs"]);
    }

    #[test]
    fn without_a_command_line_tool_every_workspace_needs_attention() {
        let mut value = base();
        value["state"] = "running".into();
        value["healthy"] = true.into();
        let context = Context {
            cli_available: false,
            folder_exists: true,
        };
        let workspace = from_status(&document(value), &context);
        assert_eq!(workspace.state, WorkspaceState::NeedsAttention);
        assert_eq!(workspace.text, NO_CLI);
        assert_eq!(workspace.actions, vec!["logs", "remove"]);
    }

    #[test]
    fn a_missing_folder_needs_attention_even_when_the_server_runs() {
        let mut value = base();
        value["state"] = "running".into();
        value["healthy"] = true.into();
        let context = Context {
            cli_available: true,
            folder_exists: false,
        };
        let workspace = from_status(&document(value), &context);
        assert_eq!(workspace.state, WorkspaceState::NeedsAttention);
        assert_eq!(
            workspace.text,
            "The folder of this workspace no longer exists: /Users/me/Dev/iocharts"
        );
    }

    #[test]
    fn a_missing_runtime_needs_attention() {
        let mut value = base();
        value["runtime_missing"] = true.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::NeedsAttention);
        assert!(workspace.text.contains("installed with is gone"), "{}", workspace.text);
    }

    #[test]
    fn a_document_with_missing_fields_is_stopped_and_not_a_panic() {
        let workspace = from_status(
            &document(serde_json::json!({"name": "bare"})),
            &ok(),
        );
        assert_eq!(workspace.state, WorkspaceState::Stopped);
        assert_eq!(workspace.address, None);
        assert_eq!(workspace.folder, "");
    }

    #[test]
    fn a_workspace_reaches_the_window_in_the_shape_it_expects() {
        // The window's `Workspace` type in `src/api.ts` is the other end of
        // this: names in camel case, the state in snake case.
        let mut value = base();
        value["state"] = "running".into();
        value["healthy"] = true.into();
        let json = serde_json::to_value(from_status(&document(value), &ok())).unwrap();
        let mut keys: Vec<&str> = json.as_object().unwrap().keys().map(String::as_str).collect();
        keys.sort_unstable();
        // By name, not by position: the order of a JSON object is not a contract.
        assert_eq!(
            keys,
            vec![
                "actions",
                "address",
                "applicationLogFile",
                "folder",
                "logFile",
                "logLevel",
                "name",
                "state",
                "text",
            ]
        );
        assert_eq!(json["state"], "running");
        assert_eq!(json["actions"], serde_json::json!(["stop", "restart", "copy_address", "logs"]));
        assert_eq!(json["address"], "http://127.0.0.1:8123");

        let mut value = base();
        value["healthy"] = false.into();
        let json = serde_json::to_value(from_status(&document(value), &ok())).unwrap();
        assert_eq!(json["state"], "stopped");
    }

    #[test]
    fn the_tooltip_counts_what_needs_attention() {
        let running = from_status(
            &document({
                let mut value = base();
                value["state"] = "running".into();
                value["healthy"] = true.into();
                value
            }),
            &ok(),
        );
        let broken = from_status(
            &document({
                let mut value = base();
                value["name"] = "demo".into();
                value
            }),
            &Context {
                cli_available: false,
                folder_exists: true,
            },
        );
        assert_eq!(tooltip(&[]), "Crystal Lattice Manage");
        assert_eq!(tooltip(&[running.clone()]), "Crystal Lattice Manage");
        assert_eq!(
            tooltip(&[running.clone(), broken.clone()]),
            "Crystal Lattice Manage: 1 needs attention"
        );
        assert_eq!(
            tooltip(&[broken, running]),
            "Crystal Lattice Manage: 1 needs attention"
        );
    }
}
