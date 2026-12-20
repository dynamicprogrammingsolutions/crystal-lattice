//! Runs the application's own code against a real `crystal-lattice`.
//!
//! The test is ignored by default. It needs a command-line tool, and it
//! registers a real service in the user's session for a few seconds:
//!
//! ```text
//! CRYSTAL_LATTICE_MANAGE_TEST_CLI=/path/to/crystal-lattice \
//!   cargo test --manifest-path src-tauri/Cargo.toml --test real_cli -- --ignored
//! ```
//!
//! Everything the tool writes goes to a temporary home: the service is
//! defined in a temporary services directory and the server runs with a
//! plugin-free configuration, so it starts in a few seconds.

use std::{
    net::TcpListener,
    path::{Path, PathBuf},
};

use crystal_lattice_manage_lib::{
    cli::Cli,
    lookup, services, state::{self, Context},
};

struct TempDir(PathBuf);

impl TempDir {
    fn new(label: &str) -> Self {
        let path = std::env::temp_dir().join(format!(
            "cl-manage-real-cli-{label}-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir_all(&path).expect("the temporary directory can be created");
        TempDir(path)
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

/// A workspace that removes its service when it goes out of scope, also when
/// the test panics, so that nothing is left in the user's session.
struct Guard<'a> {
    cli: &'a Cli,
    name: String,
    armed: bool,
}

impl Drop for Guard<'_> {
    fn drop(&mut self) {
        if self.armed {
            let _ = services::control(self.cli, "uninstall", &self.name);
        }
    }
}

/// The configuration the service tests use: no plugins, the bundled echo
/// provider. It is what the server finds when a project has no local config.
fn write_minimal_config(home: &Path) -> std::io::Result<()> {
    let directory = home.join(".crystal");
    std::fs::create_dir_all(&directory)?;
    std::fs::write(
        directory.join("config.json"),
        serde_json::json!({
            "plugin_cache_dir": home.join("cache").join("plugins"),
            "providers": {"echo_default": {"provider": "echo_openai_like", "model": "echo-fallback"}},
            "plugins": ["plugins.echo_openai_like_provider.EchoOpenAILikeProvider"],
            "agents": {"default": {"provider": "echo_default"}},
        })
        .to_string(),
    )
}

fn tool() -> Option<Cli> {
    let launcher = std::env::var_os("CRYSTAL_LATTICE_MANAGE_TEST_CLI")?;
    lookup::accept(&Cli::new(PathBuf::from(launcher)))
}

fn workspace_named<'a>(workspaces: &'a [state::Workspace], name: &str) -> &'a state::Workspace {
    workspaces
        .iter()
        .find(|workspace| workspace.name == name)
        .unwrap_or_else(|| panic!("{name} is not in the list: {workspaces:?}"))
}

#[test]
#[ignore = "needs CRYSTAL_LATTICE_MANAGE_TEST_CLI and registers a real service"]
fn a_workspace_is_installed_seen_stopped_and_removed_through_a_real_tool() {
    let Some(mut cli) = tool() else {
        eprintln!("CRYSTAL_LATTICE_MANAGE_TEST_CLI is not set or its tool did not answer; skipped");
        return;
    };

    let home = TempDir::new("home");
    let services_dir = TempDir::new("services");
    let project = TempDir::new("project");
    write_minimal_config(&home.0).unwrap();
    std::env::set_var("HOME", &home.0);
    std::env::set_var("USERPROFILE", &home.0);
    std::env::set_var("CRYSTAL_SERVICES_DIR", &services_dir.0);
    cli.env.insert("HOME".into(), home.0.to_string_lossy().into_owned());
    cli.env
        .insert("USERPROFILE".into(), home.0.to_string_lossy().into_owned());
    cli.env.insert(
        "CRYSTAL_SERVICES_DIR".into(),
        services_dir.0.to_string_lossy().into_owned(),
    );

    let port = {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.local_addr().unwrap().port()
    };
    let name = format!("manage-test-{}", std::process::id());

    assert!(services::list(&cli).unwrap().is_empty(), "the services directory starts empty");

    let installed = services::install(
        &cli,
        &services::InstallRequest {
            project_dir: project.0.to_string_lossy().into_owned(),
            name: Some(name.clone()),
            port: Some(port),
            network: false,
            bonjour: false,
        },
    )
    .expect("the tool answers");
    let outcome = services::outcome("install", &installed);
    let mut guard = Guard {
        cli: &cli,
        name: name.clone(),
        armed: true,
    };
    assert!(outcome.ok, "install failed: {}", outcome.message);
    assert_eq!(installed["state"], "running", "{installed}");

    let workspaces: Vec<state::Workspace> = services::list(&cli)
        .unwrap()
        .iter()
        .map(|status| state::from_status(status, &Context { cli_available: true, folder_exists: true }))
        .collect();
    let workspace = workspace_named(&workspaces, &name);
    assert_eq!(workspace.state, state::WorkspaceState::Running);
    assert_eq!(workspace.text, format!("Running on http://127.0.0.1:{port}"));
    assert_eq!(workspace.address.as_deref(), Some(format!("http://127.0.0.1:{port}").as_str()));
    // The tool reports the folder through its canonical path.
    let canonical_project = std::fs::canonicalize(&project.0).unwrap();
    assert_eq!(workspace.folder, canonical_project.to_string_lossy());
    assert!(workspace.actions.contains(&"stop"));
    assert_eq!(workspace.log_level, None, "no level was asked for");
    assert_eq!(
        workspace.application_log_file.as_deref(),
        Some(canonical_project.join(".crystal").join("crystal.log").to_string_lossy().as_ref())
    );
    assert!(installed.get("runtime_missing") == Some(&serde_json::json!(false)), "{installed}");

    // The log level is a property of the service; the tool says a restart applies it.
    let leveled = services::outcome(
        "set-log-level",
        &services::set_log_level(&cli, &name, Some("DEBUG")).expect("the tool answers"),
    );
    assert!(leveled.ok, "set-log-level failed: {}", leveled.message);
    assert!(leveled.message.contains("restart"), "{}", leveled.message);
    let workspaces: Vec<state::Workspace> = services::list(&cli)
        .unwrap()
        .iter()
        .map(|status| {
            state::from_status(
                status,
                &Context {
                    cli_available: true,
                    folder_exists: true,
                },
            )
        })
        .collect();
    assert_eq!(workspace_named(&workspaces, &name).log_level.as_deref(), Some("DEBUG"));
    assert!(services::set_log_level(&cli, &name, None).is_ok(), "the default level is accepted");
    let workspaces: Vec<state::Workspace> = services::list(&cli)
        .unwrap()
        .iter()
        .map(|status| {
            state::from_status(
                status,
                &Context {
                    cli_available: true,
                    folder_exists: true,
                },
            )
        })
        .collect();
    assert_eq!(workspace_named(&workspaces, &name).log_level, None);
    assert!(workspace.log_file.as_deref().is_some_and(|log| Path::new(log).is_file()), "{}", workspace.log_file.clone().unwrap_or_default());

    let stopped = services::outcome("stop", &services::control(&cli, "stop", &name).unwrap());
    assert!(stopped.ok, "stop failed: {}", stopped.message);
    let workspaces: Vec<state::Workspace> = services::list(&cli)
        .unwrap()
        .iter()
        .map(|status| state::from_status(status, &Context { cli_available: true, folder_exists: true }))
        .collect();
    assert_eq!(workspace_named(&workspaces, &name).state, state::WorkspaceState::Stopped);

    let removed = services::outcome(
        "uninstall",
        &services::control(&cli, "uninstall", &name).unwrap(),
    );
    guard.armed = false;
    assert!(removed.ok, "uninstall failed: {}", removed.message);
    assert!(services::list(&cli).unwrap().is_empty(), "nothing is left behind");
}
