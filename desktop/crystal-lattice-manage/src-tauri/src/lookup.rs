//! Finding the `crystal-lattice` command-line tool.
//!
//! The application looks in a fixed order and uses the first candidate that
//! answers:
//!
//! 1. the location saved in its settings;
//! 2. the runtime the application installed itself, behind its `current` link;
//! 3. `crystal-lattice` on `PATH`;
//! 4. the default locations of the installers.

use std::{
    ffi::{OsStr, OsString},
    path::{Path, PathBuf},
    time::Duration,
};

use serde::Serialize;
use serde_json::Value;

use crate::cli::{Cli, READ_TIMEOUT};
use crate::settings::Settings;
use crate::setup;

/// The name of the launcher on PATH.
const COMMAND: &str = "crystal-lattice";

/// What the application knows about the command-line tool it uses.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CliInfo {
    /// A tool is in use that has the `service` command.
    pub found: bool,
    /// The launcher that was found.
    pub path: Option<String>,
    /// The release of the tool, such as `0.2.5`.
    pub version: Option<String>,
    /// How the tool describes its installation, for the settings page.
    pub layout: Option<String>,
    /// Why no tool is in use, when one was found that cannot be used.
    pub problem: Option<String>,
}

/// A tool that answers as Crystal Lattice.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Found {
    /// It has the `service` command the application needs.
    Ready(Cli),
    /// It is an older release without `service`.
    WithoutService(Cli),
}

impl Found {
    pub fn cli(&self) -> &Cli {
        match self {
            Found::Ready(cli) | Found::WithoutService(cli) => cli,
        }
    }
}

/// Finds the first command-line tool that answers, preferring one that has
/// the `service` command.
pub fn find(settings: &Settings) -> Option<Found> {
    find_in(settings, home().as_deref())
}

/// `find`, with the home directory given, so that a test can look somewhere
/// else.
pub fn find_in(settings: &Settings, home: Option<&Path>) -> Option<Found> {
    let mut without_service: Option<Found> = None;
    for launcher in candidates(settings, home) {
        let cli = Cli::new(launcher);
        if !cli.launcher.is_file() || describe(&cli).is_none() {
            continue;
        }
        if supports_service(&cli) {
            return Some(Found::Ready(cli));
        }
        if without_service.is_none() {
            without_service = Some(Found::WithoutService(cli));
        }
    }
    without_service
}

/// Whether the tool can be used by the application: it answers as Crystal
/// Lattice and it has the `service` command.
pub fn accept(cli: &Cli) -> Option<Cli> {
    (cli.launcher.is_file() && describe(cli).is_some() && supports_service(cli))
        .then(|| cli.clone())
}

/// Whether the tool has the `service` command: listing the services answers
/// with a list. Listing reads only.
pub fn supports_service(cli: &Cli) -> bool {
    cli.json::<Value>(&["service", "list", "--json"], READ_TIMEOUT)
        .map(|answer| answer.is_array())
        .unwrap_or(false)
}

/// What a tool says about itself.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Description {
    pub layout: Option<String>,
    pub version: Option<String>,
}

/// Asks a candidate what it is, and returns its answer when it is Crystal
/// Lattice.
///
/// A current tool answers `version --json` with its release. An older one
/// knows only `--runtime-layout-json`.
pub fn describe(cli: &Cli) -> Option<Description> {
    let timeout = Duration::from_secs(15);
    if let Ok(answer) = cli.json::<Value>(&["version", "--json"], timeout) {
        let text = |key: &str| answer.get(key).and_then(Value::as_str).map(str::to_string);
        if text("version").is_some() {
            return Some(Description {
                layout: text("layout"),
                version: text("version"),
            });
        }
    }
    let answer = cli
        .json::<Value>(&["--runtime-layout-json"], timeout)
        .ok()?;
    answer.get("schema_version")?;
    Some(Description {
        layout: answer
            .get("layout")
            .and_then(Value::as_str)
            .map(str::to_string),
        version: None,
    })
}

/// What a tool says about itself, read once.
pub fn description(cli: &Cli) -> Description {
    describe(cli).unwrap_or(Description {
        layout: None,
        version: None,
    })
}

/// Why a tool that was found cannot be used.
pub fn problem(found: &Found) -> String {
    match found {
        Found::Ready(_) => String::new(),
        Found::WithoutService(cli) => format!(
            "The Crystal Lattice command-line tool at \"{}\" is an older release without the `service` command. Install a current release, or choose another.",
            cli.launcher.display()
        ),
    }
}

/// What the application shows about the tool in use. Nothing here runs the
/// tool: `description` is what was read when the tool was found.
pub fn info(
    cli: Option<&Cli>,
    description: Option<&Description>,
    problem: Option<&str>,
) -> CliInfo {
    let (layout, version) = match description {
        Some(description) => (description.layout.clone(), description.version.clone()),
        None => (None, None),
    };
    match cli {
        None => CliInfo {
            found: false,
            path: None,
            version: None,
            layout: None,
            problem: problem.map(str::to_string),
        },
        Some(cli) => CliInfo {
            found: true,
            path: Some(cli.launcher.to_string_lossy().into_owned()),
            version,
            layout,
            problem: None,
        },
    }
}

/// The candidates, in the order they are tried.
fn candidates(settings: &Settings, home: Option<&Path>) -> Vec<PathBuf> {
    let mut candidates = Vec::new();
    if let Some(path) = &settings.cli_path {
        candidates.push(PathBuf::from(path));
    }
    if let Some(home) = home {
        candidates.push(setup::Location::under(home).launcher());
    }
    candidates.extend(which_in(path_env().as_os_str(), COMMAND, &extensions()));
    if let Some(home) = home {
        candidates.push(home.join(".local/bin").join(launcher_name()));
        candidates.push(home.join("bin").join(launcher_name()));
        if let Some(local_app_data) = std::env::var_os("LOCALAPPDATA") {
            candidates.push(
                PathBuf::from(local_app_data)
                    .join("Programs")
                    .join("Crystal Lattice")
                    .join("bin")
                    .join("crystal-lattice.cmd"),
            );
        }
        candidates.extend(installer_runtimes(&setup::Location::under(home).root));
    }
    candidates
}

/// Every runtime the installers placed, oldest first, so that the newest is
/// tried last among them and the list stays readable when it is shown.
fn installer_runtimes(root: &Path) -> Vec<PathBuf> {
    let mut runtimes: Vec<PathBuf> = std::fs::read_dir(root)
        .map(|entries| {
            entries
                .flatten()
                .map(|entry| entry.path())
                .filter(|path| path.is_dir())
                .collect()
        })
        .unwrap_or_default();
    runtimes.sort();
    runtimes
        .into_iter()
        // The link to the version in use is a candidate of its own, earlier.
        .filter(|path| path.file_name().and_then(OsStr::to_str) != Some("current"))
        .map(|path| path.join(launcher_relative_path()))
        .collect()
}

/// The user's home directory, on every system the application runs on.
pub fn home() -> Option<PathBuf> {
    std::env::var_os("HOME")
        .or_else(|| std::env::var_os("USERPROFILE"))
        .map(PathBuf::from)
}

fn path_env() -> OsString {
    std::env::var_os("PATH").unwrap_or_default()
}

/// The launcher's file name in a runtime.
fn launcher_relative_path() -> PathBuf {
    if cfg!(windows) {
        PathBuf::from("Scripts").join("crystal-lattice.cmd")
    } else {
        PathBuf::from("bin").join(COMMAND)
    }
}

/// The name the launcher has in a directory that is on `PATH`.
fn launcher_name() -> String {
    COMMAND.to_string()
}

/// The file extensions that make a file runnable, in the order Windows tries
/// them. One empty extension elsewhere.
fn extensions() -> Vec<OsString> {
    if cfg!(windows) {
        std::env::var("PATHEXT")
            .unwrap_or_else(|_| ".COM;.EXE;.BAT;.CMD".into())
            .split(';')
            .filter(|extension| !extension.is_empty())
            .map(OsString::from)
            .collect()
    } else {
        vec![OsString::new()]
    }
}

/// Looks a command up in a `PATH` value, without consulting the environment.
pub fn which_in(path: &OsStr, name: &str, extensions: &[OsString]) -> Option<PathBuf> {
    for directory in std::env::split_paths(path) {
        for extension in extensions {
            let mut file_name = OsString::from(name);
            file_name.push(extension);
            let candidate = directory.join(file_name);
            if candidate.is_file() {
                return Some(candidate);
            }
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_command_is_found_in_a_path_directory() {
        let dir = std::env::temp_dir().join(format!("cl-manage-which-{}", std::process::id()));
        let first = dir.join("first");
        let second = dir.join("second");
        std::fs::create_dir_all(&first).unwrap();
        std::fs::create_dir_all(&second).unwrap();
        assert!(which_in(OsStr::new(&first), COMMAND, &[OsString::new()]).is_none());

        let launcher = second.join("crystal-lattice");
        std::fs::write(&launcher, "#!/bin/sh\n").unwrap();
        let path = std::env::join_paths([&first, &second]).unwrap();
        assert_eq!(
            which_in(&path, COMMAND, &[OsString::new()]),
            Some(launcher.clone())
        );
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn extensions_are_tried_in_order() {
        let dir = std::env::temp_dir().join(format!("cl-manage-ext-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join("crystal-lattice.exe"), "").unwrap();
        // Lower case, so that the test also holds on a case-sensitive file system.
        let extensions = vec![OsString::from(".com"), OsString::from(".exe")];
        assert_eq!(
            which_in(dir.as_os_str(), COMMAND, &extensions),
            Some(dir.join("crystal-lattice.exe"))
        );
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn the_application_ignores_the_current_link_when_listing_installer_runtimes() {
        let root = std::env::temp_dir().join(format!("cl-manage-root-{}", std::process::id()));
        std::fs::create_dir_all(root.join("crystal-lattice-python-runtime-v0.2.4-darwin-arm64"))
            .unwrap();
        std::fs::create_dir_all(root.join("crystal-lattice-python-runtime-v0.2.5-darwin-arm64"))
            .unwrap();
        std::fs::create_dir_all(root.join("current")).unwrap();
        let runtimes = installer_runtimes(&root);
        assert_eq!(runtimes.len(), 2, "{runtimes:?}");
        assert!(
            runtimes
                .iter()
                .all(|path| !path.to_string_lossy().contains("current")),
            "{runtimes:?}"
        );
        assert!(runtimes[0] < runtimes[1], "{runtimes:?}");
        std::fs::remove_dir_all(&root).unwrap();
    }

    /// A home directory with a tool behind the `current` link.
    #[cfg(unix)]
    fn home_with_current(name: &str, version: &str) -> PathBuf {
        use std::os::unix::fs::PermissionsExt;
        let home =
            std::env::temp_dir().join(format!("cl-manage-lookup-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&home);
        let bundle = home.join(".local/opt/crystal-lattice-cli/some-version");
        std::fs::create_dir_all(bundle.join("bin")).unwrap();
        let launcher = bundle.join("bin/crystal-lattice");
        std::fs::write(
            &launcher,
            format!(
                "#!/bin/sh\ncase \"$1\" in\n  version) printf '{{\"layout\":\"python-runtime\",\"version\":\"{version}\"}}\\n' ;;\n  service) printf '[]\\n' ;;\nesac\n"
            ),
        )
        .unwrap();
        std::fs::set_permissions(&launcher, std::fs::Permissions::from_mode(0o755)).unwrap();
        std::os::unix::fs::symlink(
            "some-version",
            home.join(".local/opt/crystal-lattice-cli/current"),
        )
        .unwrap();
        home
    }

    #[cfg(unix)]
    #[test]
    fn the_tool_the_application_installed_is_found_through_its_link() {
        let home = home_with_current("link", "0.2.5");
        let found = find_in(&Settings::default(), Some(&home)).unwrap();
        assert!(matches!(found, Found::Ready(_)));
        assert_eq!(
            found.cli().launcher,
            home.join(".local/opt/crystal-lattice-cli/current/bin/crystal-lattice")
        );
        // A location that does not answer is passed over for the link.
        let settings = Settings {
            cli_path: Some("/nonexistent/crystal-lattice".into()),
            ..Settings::default()
        };
        let found = find_in(&settings, Some(&home)).unwrap();
        assert_eq!(
            found.cli().launcher,
            home.join(".local/opt/crystal-lattice-cli/current/bin/crystal-lattice")
        );
        let _ = std::fs::remove_dir_all(home);
    }

    #[test]
    fn a_candidate_that_is_not_a_file_is_not_accepted() {
        assert!(accept(&Cli::new("/nonexistent/crystal-lattice")).is_none());
    }

    #[test]
    fn info_says_when_nothing_was_found_and_why() {
        assert_eq!(
            info(None, None, None),
            CliInfo {
                found: false,
                path: None,
                version: None,
                layout: None,
                problem: None,
            }
        );
        let older = Cli::new("/Users/me/bin/crystal-lattice");
        let text = problem(&Found::WithoutService(older));
        assert!(
            text.contains("older release without the `service` command"),
            "{text}"
        );
        assert!(text.contains("/Users/me/bin/crystal-lattice"), "{text}");
        assert_eq!(problem(&Found::Ready(Cli::new("/x"))), "");
    }
}
