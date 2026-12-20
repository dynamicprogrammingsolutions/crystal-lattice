//! What `crystal-lattice service` reports and does.
//!
//! Every server operation goes through the service command; nothing here
//! knows about service managers.

use serde::Deserialize;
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
    cli.json(
        &["service", verb, "--name", name, "--json"],
        timeout,
    )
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
    args.push("--json".into());
    args
}

/// Reads a service command's document as an outcome.
pub fn outcome(verb: &str, document: &Value) -> Outcome {
    let ok = document.get("success").and_then(Value::as_bool).unwrap_or(false);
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
        assert_eq!(document.project_dir.as_deref(), Some("/Users/me/Dev/iocharts"));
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
        };
        assert_eq!(
            install_args(&request),
            vec!["service", "install", "--project-dir", "/Users/me/Dev/iocharts", "--json"]
        );
        let request = InstallRequest {
            project_dir: "/Users/me/Dev/iocharts".into(),
            name: Some("iocharts".into()),
            port: Some(8123),
            network: true,
            bonjour: true,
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
    fn an_outcome_quotes_the_service_command() {
        let failed = outcome(
            "install",
            &json!({"success": false, "error": "the service did not become healthy within 30s"}),
        );
        assert!(!failed.ok);
        assert_eq!(failed.message, "the service did not become healthy within 30s");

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
