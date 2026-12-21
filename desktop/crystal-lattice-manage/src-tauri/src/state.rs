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
    /// How a client can reach the server, beyond `address`.
    pub reach: Reach,
}

/// The ways a client can reach a workspace's server, as the service command
/// reports them.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Reach {
    /// `http://127.0.0.1:<port>`: for Crystal Lattice Control Desktop on this
    /// computer. Never an address for a phone.
    pub local_url: Option<String>,
    /// The address for a phone on this network: only when other devices can
    /// reach the server and an address was found.
    pub network_url: Option<String>,
    /// Whether other devices on this network can reach the server.
    pub network: bool,
    /// Whether the server advertises itself on this network (Bonjour), which
    /// is experimental.
    pub bonjour: bool,
    pub bonjour_name: Option<String>,
    /// Whether the running server is in fact registered, when it says.
    pub bonjour_registered: Option<bool>,
    /// Whether the server registers with a bridge, which works from anywhere.
    pub bridge_enabled: bool,
    pub bridge_url: Option<String>,
    pub bridge_name: Option<String>,
    /// `connected`, `connecting`, `sign_in_required`, `error`, `disconnected`,
    /// or `not_configured`.
    pub bridge_state: Option<String>,
}

impl Reach {
    /// Whether a phone on this network can use the address.
    pub fn network_address(&self) -> Option<&str> {
        if self.network {
            self.network_url.as_deref()
        } else {
            None
        }
    }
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
    // What needs attention decides what can be done about it.
    #[derive(Clone, Copy, PartialEq, Eq)]
    enum Attention {
        Tool,
        Folder,
        Runtime,
        Port,
    }
    let attention = if !context.cli_available {
        Some(Attention::Tool)
    } else if !context.folder_exists {
        Some(Attention::Folder)
    } else if status.runtime_missing == Some(true) {
        Some(Attention::Runtime)
    } else if status.port_in_use == Some(true) && status.healthy != Some(true) {
        Some(Attention::Port)
    } else {
        None
    };
    let (state, text) = match attention {
        Some(Attention::Tool) => (WorkspaceState::NeedsAttention, NO_CLI.to_string()),
        Some(Attention::Folder) => (
            WorkspaceState::NeedsAttention,
            format!("The folder of this workspace no longer exists: {folder}"),
        ),
        Some(Attention::Runtime) => (
            WorkspaceState::NeedsAttention,
            "The command-line tool this workspace was installed with is gone; \
             install the service again"
                .to_string(),
        ),
        Some(Attention::Port) => (
            WorkspaceState::NeedsAttention,
            format!(
                "Needs attention: port {} is in use by another program",
                status.port.unwrap_or(0)
            ),
        ),
        None if status.healthy == Some(true) => (
            WorkspaceState::Running,
            format!(
                "Running on {}",
                address
                    .clone()
                    .unwrap_or_else(|| "an unknown address".to_string())
            ),
        ),
        None if status.startup_phase.as_deref() == Some("preparing_plugins") => {
            // The server says which plugin it is preparing, and whether it is
            // installing it. The words are the service command's.
            (
                WorkspaceState::PreparingPlugins,
                capitalize(
                    status
                        .startup_detail
                        .as_deref()
                        .unwrap_or("preparing plugins"),
                ),
            )
        }
        None => match status.state.as_str() {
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
        },
    };
    let actions = match attention {
        Some(Attention::Tool | Attention::Folder) => vec!["logs", "remove"],
        // The recorded tool is gone: the service can be installed again from
        // its own definition with the tool in use.
        Some(Attention::Runtime) => vec!["reinstall", "connect", "logs", "remove"],
        Some(Attention::Port) => vec!["connect", "logs", "remove"],
        None => actions_for(state),
    };
    Workspace {
        name: status.name.clone(),
        folder,
        state,
        text,
        address: address.clone(),
        actions,
        log_file: status.log_file.clone(),
        log_level: status.log_level.clone(),
        application_log_file: status.application_log_file.clone(),
        reach: reach_of(status, address.clone()),
    }
}

/// How a client can reach the server, from the status document. A tool that
/// reports none of it leaves everything off, with the local address.
fn reach_of(status: &StatusDocument, local: Option<String>) -> Reach {
    let address = status.address.clone().unwrap_or_default();
    let discovery = status.discovery.clone().unwrap_or_default();
    let bridge = status.bridge.clone().unwrap_or_default();
    Reach {
        local_url: address.local_url.or(local),
        network_url: address.network_url,
        network: address.network,
        bonjour: discovery.enabled,
        bonjour_name: discovery.name,
        bonjour_registered: discovery.registered,
        bridge_enabled: bridge.enabled,
        bridge_url: bridge.url,
        bridge_name: bridge.name,
        bridge_state: bridge.state,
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
    // "Connect…" comes first in every state: it is how a phone or the desktop
    // application reaches the server, and it says what is off and why.
    match state {
        // A long start must not lock the user out: it can be stopped or
        // restarted, and its log shows what it is doing.
        WorkspaceState::PreparingPlugins => vec!["connect", "stop", "restart", "logs"],
        WorkspaceState::Starting | WorkspaceState::NotAnswering => {
            vec!["connect", "stop", "restart", "logs"]
        }
        WorkspaceState::Running => vec!["connect", "stop", "restart", "copy_address", "logs"],
        WorkspaceState::Stopped | WorkspaceState::Failed => {
            vec!["connect", "start", "restart", "logs"]
        }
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
        assert_eq!(
            workspace.actions,
            vec!["connect", "stop", "restart", "copy_address", "logs"]
        );
        assert_eq!(workspace.folder, "/Users/me/Dev/iocharts");
        assert_eq!(
            workspace.log_file.as_deref(),
            Some("/Users/me/.crystal/services/iocharts/service.log")
        );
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
        assert_eq!(
            workspace.actions,
            vec!["connect", "stop", "restart", "logs"]
        );
        assert_eq!(workspace.log_level.as_deref(), Some("DEBUG"));
        assert_eq!(
            workspace.application_log_file.as_deref(),
            Some("/Users/me/Dev/iocharts/.crystal/crystal.log")
        );
        value["startup_detail"] = "installing plugin: git+https://example.com/x (4 of 12)".into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::PreparingPlugins);
        assert_eq!(
            workspace.text,
            "Installing plugin: git+https://example.com/x (4 of 12)"
        );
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
        assert_eq!(
            workspace.actions,
            vec!["connect", "stop", "restart", "logs"]
        );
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
        assert_eq!(
            workspace.actions,
            vec!["connect", "start", "restart", "logs"]
        );
    }

    #[test]
    fn a_failed_server_names_its_exit_status() {
        let mut value = base();
        value["state"] = "failed".into();
        value["last_exit_status"] = 3.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Failed);
        assert_eq!(workspace.text, "Failed (exit status 3); see the log");
        assert_eq!(
            workspace.actions,
            vec!["connect", "start", "restart", "logs"]
        );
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
        assert!(
            workspace.text.contains("installed with is gone"),
            "{}",
            workspace.text
        );
    }

    #[test]
    fn a_document_with_missing_fields_is_stopped_and_not_a_panic() {
        let workspace = from_status(&document(serde_json::json!({"name": "bare"})), &ok());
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
        let mut keys: Vec<&str> = json
            .as_object()
            .unwrap()
            .keys()
            .map(String::as_str)
            .collect();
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
                "reach",
                "state",
                "text",
            ]
        );
        assert_eq!(json["state"], "running");
        assert_eq!(
            json["actions"],
            serde_json::json!(["connect", "stop", "restart", "copy_address", "logs"])
        );
        assert_eq!(json["address"], "http://127.0.0.1:8123");

        let mut value = base();
        value["healthy"] = false.into();
        let json = serde_json::to_value(from_status(&document(value), &ok())).unwrap();
        assert_eq!(json["state"], "stopped");
    }

    #[test]
    fn a_port_held_by_another_program_needs_attention() {
        let mut value = base();
        value["port_in_use"] = true.into();
        value["detail"] = "no process is running; port 8123 is in use by another program".into();
        let workspace = from_status(&document(value.clone()), &ok());
        assert_eq!(workspace.state, WorkspaceState::NeedsAttention);
        assert_eq!(
            workspace.text,
            "Needs attention: port 8123 is in use by another program"
        );
        assert_eq!(workspace.actions, vec!["connect", "logs", "remove"]);

        // While the server itself answers, the port is its own.
        value["state"] = "running".into();
        value["healthy"] = true.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::Running);
    }

    #[test]
    fn a_missing_runtime_offers_to_install_the_service_again() {
        let mut value = base();
        value["runtime_missing"] = true.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(workspace.state, WorkspaceState::NeedsAttention);
        assert_eq!(
            workspace.actions,
            vec!["reinstall", "connect", "logs", "remove"]
        );
    }

    #[test]
    fn the_ways_to_reach_a_server_follow_what_the_tool_reports() {
        let mut value = base();
        value["state"] = "running".into();
        value["healthy"] = true.into();
        value["address"] = serde_json::json!({
            "host": "0.0.0.0", "port": 8123, "network": true,
            "local_url": "http://127.0.0.1:8123", "network_url": "http://192.168.1.20:8123"
        });
        value["discovery"] =
            serde_json::json!({"enabled": true, "name": "iocharts", "registered": true});
        value["bridge"] = serde_json::json!({
            "enabled": true, "url": "wss://bridge.example/ws/websocket",
            "name": "iocharts", "server_id": "s1", "state": "connected"
        });
        let workspace = from_status(&document(value.clone()), &ok());
        assert_eq!(
            workspace.reach.local_url.as_deref(),
            Some("http://127.0.0.1:8123")
        );
        assert_eq!(
            workspace.reach.network_url.as_deref(),
            Some("http://192.168.1.20:8123")
        );
        assert!(workspace.reach.network);
        assert_eq!(
            workspace.reach.network_address(),
            Some("http://192.168.1.20:8123")
        );
        assert_eq!(
            (
                workspace.reach.bonjour,
                workspace.reach.bonjour_name.as_deref(),
                workspace.reach.bonjour_registered
            ),
            (true, Some("iocharts"), Some(true))
        );
        assert_eq!(workspace.reach.bridge_state.as_deref(), Some("connected"));
        assert_eq!(
            workspace.reach.bridge_url.as_deref(),
            Some("wss://bridge.example/ws/websocket")
        );
        // The address the window always showed is still the local one.
        assert_eq!(workspace.address.as_deref(), Some("http://127.0.0.1:8123"));

        // On this computer only: there is no address to offer a phone.
        value["address"]["network"] = false.into();
        value["address"]["network_url"] = serde_json::Value::Null;
        let workspace = from_status(&document(value.clone()), &ok());
        assert!(!workspace.reach.network);
        assert_eq!(workspace.reach.network_address(), None);
    }

    #[test]
    fn a_tool_that_reports_none_of_it_leaves_everything_off() {
        let mut value = base();
        value["state"] = "running".into();
        value["healthy"] = true.into();
        let workspace = from_status(&document(value), &ok());
        assert_eq!(
            workspace.reach.local_url.as_deref(),
            Some("http://127.0.0.1:8123")
        );
        assert_eq!(workspace.reach.network_url, None);
        assert!(
            !workspace.reach.bonjour && !workspace.reach.bridge_enabled && !workspace.reach.network
        );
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
