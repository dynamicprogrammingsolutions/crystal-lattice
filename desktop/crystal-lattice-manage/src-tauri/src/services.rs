//! What `crystal-lattice service` reports and does.
//!
//! Every server operation goes through the service command; nothing here
//! knows about service managers.

use std::path::{Path, PathBuf};

use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;

use crate::cli::{Cli, CliError, READ_TIMEOUT, START_TIMEOUT, STOP_TIMEOUT};

/// What the service command reports about one service.
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct StatusDocument {
    pub name: String,
    /// `running`, `starting`, `degraded`, `stopped`, `failed`, or
    /// `not_installed`.
    pub state: String,
    pub detail: Option<String>,
    pub port: Option<u16>,
    pub project_dir: Option<String>,
    pub healthy: Option<bool>,
    pub backend_installed: Option<bool>,
    pub backend_running: Option<bool>,
    pub last_exit_status: Option<i32>,
    pub log_file: Option<String>,
    /// Set by the service command when the interpreter a service was
    /// installed with no longer exists.
    pub runtime_missing: Option<bool>,
    /// The service's own log level, when it has one.
    pub log_level: Option<String>,
    /// What the running server says it is doing before it answers:
    /// `preparing_plugins` or `starting`, with its words and its plugin.
    pub startup_phase: Option<String>,
    pub startup_detail: Option<String>,
    pub startup_index: Option<u32>,
    pub startup_total: Option<u32>,
    /// Where the server writes its application log.
    pub application_log_file: Option<String>,
    /// Whether another program holds the port while nothing of this service
    /// runs.
    pub port_in_use: Option<bool>,
    pub address: Option<Address>,
    pub discovery: Option<Discovery>,
    pub bridge: Option<Bridge>,
}

/// Where the server listens, and what a client on this network can use.
///
/// The tool writes these names in snake case, like every field of its
/// document; the window reads them from `Reach`, in camel case.
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct Address {
    pub host: String,
    pub port: Option<u16>,
    /// Whether other devices on this network can reach the server.
    pub network: bool,
    pub local_url: Option<String>,
    /// The address for a phone on this network, when one was found.
    pub network_url: Option<String>,
}

/// Whether the server advertises itself on this network (Bonjour).
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct Discovery {
    pub enabled: bool,
    pub name: Option<String>,
    /// Whether the running server is in fact registered, when it says.
    pub registered: Option<bool>,
}

/// The server's bridge connection.
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct Bridge {
    pub enabled: bool,
    pub url: Option<String>,
    pub name: Option<String>,
    /// `connected`, `connecting`, `sign_in_required`, `error`, `disconnected`,
    /// or `not_configured`, while the server runs.
    pub state: Option<String>,
}

/// The bridge of this computer, as the application shows it.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BridgeOverview {
    /// Whether a bridge address is configured.
    pub configured: bool,
    /// The WebSocket URL the configuration names.
    pub url: Option<String>,
    /// The host a person reads.
    pub host: Option<String>,
    /// `authenticated`, `logged_out`, `expired`, `pending`, or
    /// `temporarily_unavailable`; `None` when it could not be read.
    pub sign_in: Option<String>,
    /// Why the sign-in state could not be read, when it could not.
    pub problem: Option<String>,
}

/// What a bridge says when its address is checked.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BridgeCheck {
    pub url: String,
    pub reachable: bool,
    pub error: Option<String>,
    /// How the bridge signs people in, in a few words.
    pub sign_in: Option<String>,
}

/// A workspace the user is adding.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct InstallRequest {
    pub project_dir: String,
    pub name: Option<String>,
    pub port: Option<u16>,
    /// Whether other devices on the network may reach the server.
    pub network: bool,
    /// Whether the server is advertised through Bonjour.
    pub bonjour: bool,
    /// Whether the server registers with the bridge named in the user's
    /// configuration.
    pub bridge: bool,
    /// The name advertised on this network, when the user chose one.
    pub bonjour_service_name: Option<String>,
    /// The name at the bridge, when the user chose one.
    pub bridge_display_name: Option<String>,
}

/// What `service reinstall` may change; `None` leaves a thing as it is.
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct ReinstallRequest {
    pub network: Option<bool>,
    pub bonjour: Option<bool>,
    pub bridge: Option<bool>,
    /// An empty string clears the name, so the workspace's own is used.
    pub bonjour_service_name: Option<String>,
    pub bridge_display_name: Option<String>,
    pub port: Option<u16>,
}

/// The outcome of one service command, in the words of the service command.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Outcome {
    pub ok: bool,
    pub message: String,
    pub document: Value,
}

/// Lists every installed service.
pub fn list(cli: &Cli) -> Result<Vec<StatusDocument>, CliError> {
    // `--json` belongs to the service command, so it comes after it.
    cli.json(&["service", "list", "--json"], READ_TIMEOUT)
}

/// Sets the log level of a service; `None` is the server's own default. The
/// level applies when the server starts again.
pub fn set_log_level(cli: &Cli, name: &str, level: Option<&str>) -> Result<Value, CliError> {
    cli.json(
        &[
            "service",
            "set-log-level",
            "--name",
            name,
            "--level",
            level.unwrap_or("default"),
            "--json",
        ],
        READ_TIMEOUT,
    )
}

/// Starts, stops, restarts, or removes a service.
pub fn control(cli: &Cli, verb: &str, name: &str) -> Result<Value, CliError> {
    let timeout = match verb {
        "stop" | "uninstall" => STOP_TIMEOUT,
        _ => START_TIMEOUT,
    };
    cli.json(&["service", verb, "--name", name, "--json"], timeout)
}

/// Installs and starts a workspace's server as a service.
pub fn install(cli: &Cli, request: &InstallRequest) -> Result<Value, CliError> {
    let args = install_args(request);
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    cli.json(&args, START_TIMEOUT)
}

/// The arguments of `service install` for a workspace.
pub fn install_args(request: &InstallRequest) -> Vec<String> {
    let mut args: Vec<String> = vec![
        "service".into(),
        "install".into(),
        "--project-dir".into(),
        request.project_dir.clone(),
    ];
    if let Some(name) = &request.name {
        args.push("--name".into());
        args.push(name.clone());
    }
    if let Some(port) = request.port {
        args.push("--port".into());
        args.push(port.to_string());
    }
    if request.network {
        args.push("--host".into());
        args.push("0.0.0.0".into());
    }
    if request.bonjour {
        args.push("--enable-bonjour".into());
    }
    if request.bridge {
        args.push("--enable-bridge".into());
    }
    // A name is passed only when one was typed: otherwise the server uses the
    // workspace's own.
    for (option, name) in [
        ("--bonjour-service-name", &request.bonjour_service_name),
        ("--bridge-display-name", &request.bridge_display_name),
    ] {
        if let Some(name) = name.as_ref().filter(|name| !name.trim().is_empty()) {
            args.push(option.into());
            args.push(name.clone());
        }
    }
    args.push("--json".into());
    args
}

/// Installs a service again from its own definition, changing what the
/// request names. A running service is stopped and started again.
pub fn reinstall(cli: &Cli, name: &str, request: &ReinstallRequest) -> Result<Value, CliError> {
    let args = reinstall_args(name, request);
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    cli.json(&args, START_TIMEOUT)
}

/// The arguments of `service reinstall` for a workspace.
///
/// The option names avoid being prefixes of the top-level command's own
/// options, which would be read as ambiguous there.
pub fn reinstall_args(name: &str, request: &ReinstallRequest) -> Vec<String> {
    let mut args: Vec<String> = vec![
        "service".into(),
        "reinstall".into(),
        "--name".into(),
        name.into(),
    ];
    match request.network {
        Some(true) => args.push("--network".into()),
        Some(false) => args.push("--local-only".into()),
        None => {}
    }
    match request.bonjour {
        Some(true) => args.push("--advertise".into()),
        Some(false) => args.push("--no-advertise".into()),
        None => {}
    }
    match request.bridge {
        Some(true) => args.push("--use-bridge".into()),
        Some(false) => args.push("--no-bridge".into()),
        None => {}
    }
    for (option, value) in [
        ("--bonjour-service-name", &request.bonjour_service_name),
        ("--bridge-display-name", &request.bridge_display_name),
    ] {
        if let Some(value) = value {
            args.push(option.into());
            args.push(value.clone());
        }
    }
    if let Some(port) = request.port {
        args.push("--port".into());
        args.push(port.to_string());
    }
    args.push("--json".into());
    args
}

/// The user's configuration file, where the bridge address lives.
pub fn user_config_path() -> Option<PathBuf> {
    crate::lookup::home().map(|home| home.join(".crystal").join("config.json"))
}

/// Reads one value of a configuration file; `None` when it is not set.
pub fn config_get(cli: &Cli, path: &str, file: &Path) -> Result<Option<String>, CliError> {
    let file = file.to_string_lossy().to_string();
    let document: Value = cli.json(
        &["config", "get", path, "--config", &file, "--json"],
        READ_TIMEOUT,
    )?;
    Ok(document
        .get("found")
        .and_then(Value::as_bool)
        .unwrap_or(false)
        .then(|| document.get("value"))
        .flatten()
        .and_then(Value::as_str)
        .map(str::to_string))
}

/// Sets one value of a configuration file, leaving the rest of its text.
pub fn config_set(cli: &Cli, path: &str, value: &str, file: &Path) -> Result<(), CliError> {
    let file = file.to_string_lossy().to_string();
    let document: Value = cli.json(
        &["config", "set", path, value, "--config", &file, "--json"],
        READ_TIMEOUT,
    )?;
    command_succeeded("config set", document)
}

/// Removes one value of a configuration file.
pub fn config_unset(cli: &Cli, path: &str, file: &Path) -> Result<(), CliError> {
    let file = file.to_string_lossy().to_string();
    let document: Value = cli.json(
        &["config", "unset", path, "--config", &file, "--json"],
        READ_TIMEOUT,
    )?;
    command_succeeded("config unset", document)
}

/// A command that reports failure in its document.
fn command_succeeded(what: &str, document: Value) -> Result<(), CliError> {
    match document.get("error").and_then(Value::as_str) {
        Some(error) => Err(CliError::InvalidOutput(format!("{what}: {error}"))),
        None => Ok(()),
    }
}

/// The demonstration bridge's address, as the tool would use it. Nothing is
/// asked of the bridge.
pub fn default_bridge_address(cli: &Cli) -> Result<String, CliError> {
    let document: Value = cli.json(
        &["bridge", "check", "--default", "--address-only", "--json"],
        READ_TIMEOUT,
    )?;
    document
        .get("url")
        .and_then(Value::as_str)
        .map(str::to_string)
        .ok_or_else(|| CliError::InvalidOutput("the tool did not say the address".into()))
}

/// Asks the bridge at `address` (or the demonstration bridge) how it is.
pub fn check_bridge(cli: &Cli, address: Option<&str>) -> Result<BridgeCheck, CliError> {
    let mut args: Vec<&str> = vec!["bridge", "check"];
    match address {
        Some(address) if !address.trim().is_empty() => args.extend(["--url", address]),
        _ => args.push("--default"),
    }
    args.push("--json");
    // The tool answers with a document whether or not the bridge answered.
    let document: Value = cli.json(&args, READ_TIMEOUT)?;
    Ok(BridgeCheck {
        url: document
            .get("url")
            .and_then(Value::as_str)
            .unwrap_or_default()
            .to_string(),
        reachable: document
            .get("reachable")
            .and_then(Value::as_bool)
            .unwrap_or(false),
        error: document
            .get("error")
            .and_then(Value::as_str)
            .map(str::to_string),
        sign_in: document
            .get("sign_in")
            .and_then(Value::as_str)
            .map(str::to_string),
    })
}

/// Whether this computer is signed in to the configured bridge: the
/// `auth_status` of `auth status bridge`.
pub fn bridge_sign_in_status(cli: &Cli) -> Result<Value, CliError> {
    cli.json(&["auth", "status", "bridge", "--json"], READ_TIMEOUT)
}

/// The host of a bridge address, for a person to read.
pub fn bridge_host(url: &str) -> String {
    let without_scheme = url.split_once("://").map(|(_, rest)| rest).unwrap_or(url);
    without_scheme
        .split(['/', '?', '#'])
        .next()
        .unwrap_or(without_scheme)
        .trim_end_matches('/')
        .to_string()
}

/// Reads a service command's document as an outcome.
pub fn outcome(verb: &str, document: &Value) -> Outcome {
    let ok = document
        .get("success")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    let message = match (ok, document.get("error")) {
        (false, Some(error)) => error
            .as_str()
            .or_else(|| error.as_object().map(|_| "{error}"))
            .unwrap_or("the service command reported an error")
            .to_string(),
        _ => document
            .get("detail")
            // Some documents say what to do next instead of what happened.
            .or_else(|| document.get("note"))
            .and_then(Value::as_str)
            .map(|detail| detail.to_string())
            .unwrap_or_else(|| format!("The service command {verb} finished.")),
    };
    Outcome {
        ok,
        message,
        document: document.clone(),
    }
}

/// Reads the log file of a service from its end.
///
/// The file is read backwards in chunks so that a long log costs no more than
/// the requested lines.
pub fn read_log_tail(path: &std::path::Path, lines: usize) -> std::io::Result<String> {
    use std::io::{Read, Seek, SeekFrom};

    let mut file = std::fs::File::open(path)?;
    let size = file.metadata()?.len();
    let mut text = String::new();
    let mut position = size;
    let chunk = 64 * 1024u64;
    while position > 0 && text.lines().count() <= lines {
        let start = position.saturating_sub(chunk);
        file.seek(SeekFrom::Start(start))?;
        let mut bytes = vec![0u8; (position - start) as usize];
        file.read_exact(&mut bytes)?;
        text = format!("{}{}", String::from_utf8_lossy(&bytes), text);
        position = start;
    }
    let all: Vec<&str> = text.lines().collect();
    let start = all.len().saturating_sub(lines);
    Ok(all[start..].join("\n"))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn a_status_document_is_read_with_only_its_known_fields() {
        let document: StatusDocument = serde_json::from_value(json!({
            "action": "status",
            "backend": "launchd",
            "backend_installed": true,
            "backend_running": true,
            "detail": "HTTP health check passed",
            "healthy": true,
            "last_exit_status": null,
            "log_file": "/Users/me/.crystal/services/iocharts/service.log",
            "name": "iocharts",
            "pid": 51234,
            "port": 8123,
            "project_dir": "/Users/me/Dev/iocharts",
            "services_root": "/Users/me/.crystal/services",
            "state": "running",
            "success": true,
            "supervisor_pid": 51233
        }))
        .unwrap();
        assert_eq!(document.name, "iocharts");
        assert_eq!(document.state, "running");
        assert_eq!(document.port, Some(8123));
        assert_eq!(
            document.project_dir.as_deref(),
            Some("/Users/me/Dev/iocharts")
        );
        assert_eq!(document.healthy, Some(true));
        assert_eq!(document.runtime_missing, None);
    }

    #[test]
    fn install_arguments_carry_what_was_chosen_and_nothing_else() {
        let request = InstallRequest {
            project_dir: "/Users/me/Dev/iocharts".into(),
            name: None,
            port: None,
            network: false,
            bonjour: false,
            bridge: false,
            bonjour_service_name: None,
            bridge_display_name: None,
        };
        assert_eq!(
            install_args(&request),
            vec![
                "service",
                "install",
                "--project-dir",
                "/Users/me/Dev/iocharts",
                "--json"
            ]
        );
        let request = InstallRequest {
            project_dir: "/Users/me/Dev/iocharts".into(),
            name: Some("iocharts".into()),
            port: Some(8123),
            network: true,
            bonjour: true,
            bridge: false,
            bonjour_service_name: None,
            bridge_display_name: None,
        };
        assert_eq!(
            install_args(&request),
            vec![
                "service",
                "install",
                "--project-dir",
                "/Users/me/Dev/iocharts",
                "--name",
                "iocharts",
                "--port",
                "8123",
                "--host",
                "0.0.0.0",
                "--enable-bonjour",
                "--json",
            ]
        );
    }

    #[test]
    fn install_arguments_carry_the_bridge_and_the_names_only_when_chosen() {
        let plain = InstallRequest {
            project_dir: "/srv/demo".into(),
            name: Some("demo".into()),
            port: None,
            network: true,
            bonjour: true,
            bridge: false,
            bonjour_service_name: None,
            bridge_display_name: None,
        };
        assert_eq!(
            install_args(&plain),
            vec![
                "service",
                "install",
                "--project-dir",
                "/srv/demo",
                "--name",
                "demo",
                "--host",
                "0.0.0.0",
                "--enable-bonjour",
                "--json"
            ]
        );
        let chosen = InstallRequest {
            bridge: true,
            bonjour_service_name: Some("Charts on the network".into()),
            bridge_display_name: Some("  ".into()),
            ..plain.clone()
        };
        // The bridge checkbox adds no address: the configuration has it.
        assert_eq!(
            install_args(&chosen),
            vec![
                "service",
                "install",
                "--project-dir",
                "/srv/demo",
                "--name",
                "demo",
                "--host",
                "0.0.0.0",
                "--enable-bonjour",
                "--enable-bridge",
                "--bonjour-service-name",
                "Charts on the network",
                "--json"
            ]
        );
    }

    #[test]
    fn reinstall_arguments_name_only_what_was_asked() {
        let nothing = ReinstallRequest::default();
        assert_eq!(
            reinstall_args("demo", &nothing),
            vec!["service", "reinstall", "--name", "demo", "--json"]
        );
        let reach = ReinstallRequest {
            network: Some(true),
            bonjour: Some(true),
            bridge: Some(true),
            ..ReinstallRequest::default()
        };
        assert_eq!(
            reinstall_args("demo", &reach),
            vec![
                "service",
                "reinstall",
                "--name",
                "demo",
                "--network",
                "--advertise",
                "--use-bridge",
                "--json"
            ]
        );
        let back = ReinstallRequest {
            network: Some(false),
            bonjour: Some(false),
            bridge: Some(false),
            bonjour_service_name: Some(String::new()),
            bridge_display_name: Some("At the bridge".into()),
            port: Some(9000),
        };
        assert_eq!(
            reinstall_args("demo", &back),
            vec![
                "service",
                "reinstall",
                "--name",
                "demo",
                "--local-only",
                "--no-advertise",
                "--no-bridge",
                "--bonjour-service-name",
                "",
                "--bridge-display-name",
                "At the bridge",
                "--port",
                "9000",
                "--json"
            ]
        );
    }

    #[test]
    fn a_status_document_is_read_with_its_ways_to_reach_it() {
        let document: StatusDocument = serde_json::from_value(json!({
            "name": "demo", "state": "running", "port": 8123,
            "port_in_use": false,
            "address": {"host": "0.0.0.0", "port": 8123, "network": true,
                        "local_url": "http://127.0.0.1:8123", "network_url": "http://10.0.0.7:8123"},
            "discovery": {"enabled": true, "name": "demo", "registered": true},
            "bridge": {"enabled": true, "url": "wss://b.example/ws/websocket", "name": "demo", "state": "sign_in_required"}
        }))
        .unwrap();
        assert_eq!(document.port_in_use, Some(false));
        assert_eq!(
            document.address.map(|a| a.network_url),
            Some(Some("http://10.0.0.7:8123".into()))
        );
        assert_eq!(document.discovery.map(|d| d.registered), Some(Some(true)));
        assert_eq!(
            document.bridge.map(|b| b.state),
            Some(Some("sign_in_required".into()))
        );
    }

    #[test]
    fn the_host_of_a_bridge_address_is_what_a_person_reads() {
        assert_eq!(
            bridge_host("wss://bridgedemo.crystallattice.dev/ws/websocket"),
            "bridgedemo.crystallattice.dev"
        );
        assert_eq!(
            bridge_host("ws://localhost:4000/ws/websocket"),
            "localhost:4000"
        );
        assert_eq!(bridge_host("bridge.example"), "bridge.example");
        assert_eq!(
            bridge_host("wss://bridge.example:8443/"),
            "bridge.example:8443"
        );
    }

    #[test]
    fn an_outcome_quotes_the_service_command() {
        let failed = outcome(
            "install",
            &json!({"success": false, "error": "the service did not become healthy within 30s"}),
        );
        assert!(!failed.ok);
        assert_eq!(
            failed.message,
            "the service did not become healthy within 30s"
        );

        let started = outcome(
            "start",
            &json!({"success": true, "state": "running", "detail": "HTTP health check passed"}),
        );
        assert!(started.ok);
        assert_eq!(started.message, "HTTP health check passed");

        let empty = outcome("stop", &json!({"success": true}));
        assert!(empty.ok);
        assert_eq!(empty.message, "The service command stop finished.");

        let noted = outcome(
            "set-log-level",
            &json!({"success": true, "note": "applies when the server starts again"}),
        );
        assert_eq!(noted.message, "applies when the server starts again");
    }

    #[test]
    fn the_log_tail_returns_the_last_lines() -> std::io::Result<()> {
        let dir = std::env::temp_dir().join(format!("cl-manage-log-{}", std::process::id()));
        std::fs::create_dir_all(&dir)?;
        let path = dir.join("service.log");
        std::fs::write(&path, "first\nsecond\nthird\nfourth\n")?;
        assert_eq!(read_log_tail(&path, 2)?, "third\nfourth");
        assert_eq!(read_log_tail(&path, 50)?, "first\nsecond\nthird\nfourth");
        std::fs::remove_dir_all(&dir)?;
        Ok(())
    }

    #[test]
    fn an_empty_path_gives_an_error_and_not_a_panic() {
        let dir = std::env::temp_dir().join(format!("cl-manage-missing-{}", std::process::id()));
        assert!(read_log_tail(&dir.join("none.log"), 5).is_err());
    }
}
