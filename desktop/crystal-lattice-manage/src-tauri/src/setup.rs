//! Setting up the command-line tool.
//!
//! The application installs a released archive, unchanged, into the stable
//! location under the root the script installers use, and adds a `current`
//! link: a symbolic link on macOS and Linux, a directory junction on Windows.
//! The application uses the tool through that link, and a service it installs
//! records an interpreter path through it. An upgrade then installs a new
//! version directory and moves the link: a running service is untouched, and
//! its next restart runs the new version.
//!
//! Nothing installed before is changed until the new tool has answered from
//! where it was unpacked.

use std::{
    ffi::OsStr,
    fs,
    io::{Read, Write},
    path::{Path, PathBuf},
    time::Duration,
};
// The archive is unpacked with the system `tar`: on macOS and Linux always,
// on Windows first, where the system's tar reads zip archives too.
use std::process::{Command, Stdio};

use serde::Serialize;
use serde_json::Value;

use crate::cli::{Cli, READ_TIMEOUT};

/// The name of the released archives, before `-v<version>-<target>`.
pub const ARCHIVE_PACKAGE: &str = "crystal-lattice-python-runtime";
/// The root, under the user's home directory, that the script installers use.
pub const INSTALL_ROOT: &str = ".local/opt/crystal-lattice-cli";
/// Where the current release is published.
pub const DOWNLOAD_BASE_URL: &str = "https://download.crystallattice.dev/crystal-lattice-cli";
/// The name the application gives the archive it ships with. A build from a
/// source checkout names one with this variable instead.
pub const BUNDLED_ARCHIVE_ENV: &str = "CRYSTAL_LATTICE_MANAGE_BUNDLED_ARCHIVE";
/// A development aid: another root, so that a run from a source checkout
/// leaves the user's own installation alone.
pub const INSTALL_ROOT_ENV: &str = "CRYSTAL_LATTICE_MANAGE_INSTALL_ROOT";
/// A development aid: the directory the `crystal-lattice` command is written
/// to, instead of the one chosen on `PATH`.
pub const COMMAND_DIR_ENV: &str = "CRYSTAL_LATTICE_MANAGE_COMMAND_DIR";
/// The directory, inside the application's resources, that holds the archive.
pub const BUNDLED_DIRECTORY: &str = "cli";

const CURRENT: &str = "current";
const LATEST_MARKER: &str = "latest.txt";
const TAG_PREFIX: &str = "crystal-lattice-cli-v";
const DOWNLOAD_CHUNK: usize = 256 * 1024;
/// How long a freshly installed tool may take to answer its first check.
///
/// Its first start is slow while the system reads the tens of thousands of
/// new files: measured at 84 seconds on one Windows machine, with 8 to 12
/// seconds for every start after that. A tool that is found on `PATH` has
/// usually started before and keeps the short timeout.
const FIRST_START_TIMEOUT: Duration = Duration::from_secs(600);

/// Where the stable location is on this machine.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Location {
    /// The installers' root: `~/.local/opt/crystal-lattice-cli`.
    pub root: PathBuf,
}

impl Location {
    /// The location under a home directory.
    pub fn under(home: &Path) -> Location {
        Location {
            root: home.join(INSTALL_ROOT),
        }
    }

    /// The location on this machine. A root named by
    /// `CRYSTAL_LATTICE_MANAGE_INSTALL_ROOT` wins, for development.
    pub fn detect() -> Result<Location, String> {
        if let Some(root) = std::env::var_os(INSTALL_ROOT_ENV).filter(|value| !value.is_empty()) {
            return Ok(Location {
                root: PathBuf::from(root),
            });
        }
        let home = std::env::var_os("HOME")
            .or_else(|| std::env::var_os("USERPROFILE"))
            .ok_or_else(|| "The home directory is not known, so there is no place to install the command-line tool.".to_string())?;
        Ok(Location::under(Path::new(&home)))
    }

    /// The link to the version in use.
    pub fn current(&self) -> PathBuf {
        self.root.join(CURRENT)
    }

    /// The directory of one version.
    pub fn version_dir(&self, stem: &str) -> PathBuf {
        self.root.join(stem)
    }

    /// Where an archive is unpacked before anything installed before changes.
    pub fn staging_dir(&self, stem: &str) -> PathBuf {
        self.root.join(format!(".{stem}.staging"))
    }

    /// The tool in use, through the `current` link.
    pub fn launcher(&self) -> PathBuf {
        launcher_in(&self.current())
    }
}

/// The launcher inside a bundle.
pub fn launcher_in(bundle: &Path) -> PathBuf {
    if cfg!(windows) {
        bundle.join("Scripts").join("crystal-lattice.cmd")
    } else {
        bundle.join("bin").join("crystal-lattice")
    }
}

/// The identifier of this system in the archive names.
pub fn target() -> Result<&'static str, String> {
    match (std::env::consts::OS, std::env::consts::ARCH) {
        ("macos", "aarch64") => Ok("darwin-arm64"),
        ("macos", "x86_64") => Ok("darwin-amd64"),
        ("linux", "x86_64") => Ok("linux-amd64"),
        ("linux", "aarch64") => Ok("linux-arm64"),
        ("windows", "x86_64") => Ok("windows-amd64"),
        ("windows", "aarch64") => Ok("windows-arm64"),
        (os, arch) => Err(format!("This system is not supported: {os} on {arch}.")),
    }
}

/// The file name extension of the archives for a system, with its dot.
fn extension_for(target: &str) -> &'static str {
    if target.starts_with("windows-") {
        ".zip"
    } else {
        ".tar.gz"
    }
}

/// The name of the archive of a version for a system.
pub fn archive_name(stem: &str, target: &str) -> String {
    format!("{stem}{}", extension_for(target))
}

/// The directory an installed version is given: the archive's own name
/// without the product's prefix (`v0.2.5-windows-arm64`).
///
/// Windows caps a path at 260 characters unless long paths are switched on
/// for the machine, which is not the default, and the tool's files lie up
/// to 169 characters deep inside its bundle. Every character saved here is
/// one that the account's name may use (measured 2026-12-23: with the
/// archive's long name, 149 to 294 files were out of reach; with this name
/// and the tool's shorter paths, none for account names up to about 24
/// characters).
pub fn folder_of(stem: &str) -> String {
    stem.strip_prefix(&format!("{ARCHIVE_PACKAGE}-"))
        .unwrap_or(stem)
        .to_string()
}

/// The archive's directory name, when the file is an archive for `target`.
pub fn stem_from_archive_name(name: &str, target: &str) -> Option<String> {
    let extension = extension_for(target);
    let stem = name.strip_suffix(extension)?;
    (stem.starts_with(ARCHIVE_PACKAGE) && version_of(stem, target).is_some())
        .then(|| stem.to_string())
}

/// The version in an archive's directory name, which ends in the system.
pub fn version_of(stem: &str, target: &str) -> Option<String> {
    let rest = stem
        .strip_prefix(ARCHIVE_PACKAGE)?
        .strip_prefix("-v")?
        .strip_suffix(&format!("-{target}"))?;
    (!rest.is_empty()).then(|| rest.to_string())
}

/// Where an installation comes from.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Source {
    /// The archive shipped inside the application's installer.
    Bundled(PathBuf),
    /// The current release, downloaded.
    Download,
}

/// The archive shipped inside the application, when there is one.
pub fn bundled_archive(resource_dir: &Path) -> Option<PathBuf> {
    let named = std::env::var_os(BUNDLED_ARCHIVE_ENV).filter(|value| !value.is_empty());
    let candidates: Vec<PathBuf> = match named {
        Some(path) => vec![PathBuf::from(path)],
        None => std::fs::read_dir(resource_dir.join(BUNDLED_DIRECTORY))
            .ok()?
            .flatten()
            .map(|entry| entry.path())
            .collect(),
    };
    let target = target().ok()?;
    candidates
        .into_iter()
        .filter(|path| {
            path.is_file()
                && path
                    .file_name()
                    .and_then(OsStr::to_str)
                    .and_then(|name| stem_from_archive_name(name, target))
                    .is_some()
        })
        .max()
}

/// What is happening while the tool is installed.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(tag = "step", rename_all = "camelCase")]
pub enum Progress {
    Downloading {
        version: String,
        received: u64,
        total: Option<u64>,
    },
    Unpacking {
        version: String,
    },
    Verifying {
        version: String,
    },
    Linking {
        version: String,
    },
}

/// Receives what is happening while the tool is installed.
pub type Reporter<'a> = &'a (dyn Fn(Progress) + Send + Sync);

/// What an installation left behind.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Installed {
    pub version: String,
    /// The tool in use, through the `current` link.
    pub launcher: PathBuf,
    /// The `crystal-lattice` command that was written, when one was.
    pub command: Option<PathBuf>,
    /// Whether that command's directory is on `PATH`.
    pub command_on_path: bool,
    /// On Windows with long paths switched off: how many of the tool's files
    /// lie beyond the system's path limit under this account name, so that
    /// parts of the tool will not work (0 when none, or elsewhere).
    pub beyond_limit: usize,
}

/// Windows limits a path to this many characters unless long paths are
/// switched on for the machine (`LongPathsEnabled`, one registry value),
/// which is not the default.
pub const WINDOWS_PATH_LIMIT: usize = 260;

/// How many of paths of the given lengths (in characters) reach the limit.
pub fn count_beyond_limit(lengths: impl Iterator<Item = usize>, limit: usize) -> usize {
    lengths.filter(|length| *length >= limit).count()
}

/// Installs the tool into the stable location.
///
/// `command_dir` names where the `crystal-lattice` command is written; when
/// it is `None`, the directory is chosen on `PATH` as the script installers
/// do.
pub fn install(
    source: &Source,
    location: &Location,
    command_dir: Option<&Path>,
    report: Reporter,
) -> Result<Installed, String> {
    let target = target()?;
    let mut downloaded: Option<PathBuf> = None;
    let (archive, stem, version) = match source {
        Source::Bundled(path) => {
            let name = path.file_name().and_then(OsStr::to_str).ok_or_else(|| {
                format!("The bundled archive has no file name: {}", path.display())
            })?;
            let stem = stem_from_archive_name(name, target).ok_or_else(|| {
                format!("The bundled archive {name} was not built for this system ({target}).")
            })?;
            let version = version_of(&stem, target).unwrap_or_default();
            (path.clone(), stem, version)
        }
        Source::Download => {
            let version = latest_version()?;
            let stem = format!("{ARCHIVE_PACKAGE}-v{version}-{target}");
            let directory =
                std::env::temp_dir().join(format!("crystal-lattice-manage-{}", std::process::id()));
            fs::create_dir_all(&directory)
                .map_err(|error| format!("The download could not be started: {error}"))?;
            let path = directory.join(archive_name(&stem, target));
            downloaded = Some(path.clone());
            report(Progress::Downloading {
                version: version.clone(),
                received: 0,
                total: None,
            });
            download(
                &format!("{DOWNLOAD_BASE_URL}/{}", archive_name(&stem, target)),
                &path,
                &version,
                report,
            )?;
            (path, stem, version)
        }
    };
    let result = install_archive(&archive, &stem, &version, location, command_dir, report);
    if let Some(path) = &downloaded {
        let _ = fs::remove_file(path);
        if let Some(directory) = path.parent() {
            let _ = fs::remove_dir(directory);
        }
    }
    result
}

/// The version the download domain names as current.
pub fn latest_version() -> Result<String, String> {
    let text = fetch_text(&format!("{DOWNLOAD_BASE_URL}/{LATEST_MARKER}"))?;
    version_from_tag(text.trim()).ok_or_else(|| {
        format!(
            "The download domain did not name a current release: {}",
            text.trim()
        )
    })
}

/// The version in a release tag, which is written with or without its prefix.
pub fn version_from_tag(tag: &str) -> Option<String> {
    let version = tag
        .trim()
        .strip_prefix(TAG_PREFIX)
        .unwrap_or_else(|| tag.trim());
    let version = version.strip_prefix('v').unwrap_or(version);
    (!version.is_empty()
        && version
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '.' || c == '-' || c == '+'))
    .then(|| version.to_string())
}

fn install_archive(
    archive: &Path,
    stem: &str,
    version: &str,
    location: &Location,
    command_dir: Option<&Path>,
    report: Reporter,
) -> Result<Installed, String> {
    fs::create_dir_all(&location.root)
        .map_err(|error| format!("{} could not be created: {error}", location.root.display()))?;
    // The archive's directory is named by its long name; the version is
    // installed under the short one (see `folder_of`).
    let folder = folder_of(stem);
    let version_dir = location.version_dir(&folder);
    // A version that is already there and answers is kept as it is: a
    // service may be running from it. Nothing is unpacked in that case.
    if launcher_in(&version_dir).is_file()
        && check(&launcher_in(&version_dir), FIRST_START_TIMEOUT).is_ok()
    {
        return finish(
            &folder,
            version,
            location,
            command_dir,
            beyond_limit_for(archive, &version_dir),
        );
    }
    let staging = location.staging_dir(&folder);
    let _ = fs::remove_dir_all(&staging);
    fs::create_dir_all(&staging)
        .map_err(|error| format!("{} could not be created: {error}", staging.display()))?;
    report(Progress::Unpacking {
        version: version.to_string(),
    });
    let unpacked = staging.join(stem);
    let staged = staging.join(&folder);
    let unpacked = (|| {
        extract(archive, &staging)?;
        if !launcher_in(&unpacked).is_file() {
            return Err(format!(
                "The archive did not contain the launcher {}.",
                launcher_in(&unpacked).display()
            ));
        }
        // Given its short name where it was unpacked (a rename inside the
        // staging folder): the archive's own directory name is 52 characters
        // long, and no place needs to be that deep.
        if staged != unpacked {
            let _ = fs::remove_dir_all(&staged);
            fs::rename(&unpacked, &staged).map_err(|error| {
                format!(
                    "{} could not be given its short name: {error}",
                    unpacked.display()
                )
            })?;
        }
        Ok(staged)
    })();
    let staged = match unpacked {
        Ok(staged) => staged,
        Err(error) => {
            let _ = fs::remove_dir_all(&staging);
            return Err(error);
        }
    };
    // Into its place before it is checked. Windows limits a path to 260
    // characters unless long paths are switched on for the machine, and the
    // tool must answer from where it will live: a staging place is deeper
    // than the place itself (by 30 characters here), and a tool that fits
    // its place has refused to start from a deeper one. The place is free,
    // or holds a remnant of this version that does not answer (one that
    // answers was kept above); the link to the tool in use moves only after
    // the check.
    let beyond_limit = beyond_limit_for(archive, &version_dir);
    if version_dir.exists() {
        fs::remove_dir_all(&version_dir)
            .map_err(|error| format!("{} could not be replaced: {error}", version_dir.display()))?;
    }
    fs::rename(&staged, &version_dir).map_err(|error| {
        format!(
            "{} could not be moved into place: {error}",
            staged.display()
        )
    })?;
    report(Progress::Verifying {
        version: version.to_string(),
    });
    // Checked from where it lives. Its first start is the slow one, so it
    // has the time a first start takes. One that does not answer is removed
    // again: what was there before was nothing, or a remnant.
    if let Err(error) = check(&launcher_in(&version_dir), FIRST_START_TIMEOUT) {
        let _ = fs::remove_dir_all(&version_dir);
        let _ = fs::remove_dir_all(&staging);
        let why = if beyond_limit > 0 {
            format!(
                " {} of this version's files lie beyond Windows' limit of {WINDOWS_PATH_LIMIT} \
                 characters under this account name, because long paths are switched off \
                 for this machine (LongPathsEnabled), which may be the cause.",
                beyond_limit
            )
        } else {
            String::new()
        };
        return Err(format!(
            "Version {version} of the command-line tool could not be used. {error}{why} \
             Nothing installed before was changed."
        ));
    }
    let _ = fs::remove_dir_all(&staging);
    report(Progress::Linking {
        version: version.to_string(),
    });
    finish(&folder, version, location, command_dir, beyond_limit)
}

/// How many of an archive's files would lie beyond Windows' path limit at
/// ``place`` when long paths are switched off; 0 elsewhere, or with them on.
fn beyond_limit_for(archive: &Path, place: &Path) -> usize {
    #[cfg(windows)]
    {
        if long_paths_enabled() {
            return 0;
        }
        match files_beyond_limit(archive, place) {
            Ok(count) => count,
            Err(_) => 0,
        }
    }
    #[cfg(not(windows))]
    {
        let _ = (archive, place);
        0
    }
}

#[cfg(windows)]
fn long_paths_enabled() -> bool {
    let answer = Command::new("reg")
        .args([
            "query",
            r"HKLM\SYSTEM\CurrentControlSet\Control\FileSystem",
            "/v",
            "LongPathsEnabled",
        ])
        .stdin(Stdio::null())
        .output();
    match answer {
        Ok(output) => String::from_utf8_lossy(&output.stdout)
            .lines()
            .any(|line| line.split_whitespace().any(|field| field == "0x1")),
        Err(_) => false,
    }
}

/// The archive's files whose whole path at ``place`` reaches the limit. The
/// archive unpacks one directory of its own name; the version's files lie
/// under it, and they are the ones that count.
#[cfg(windows)]
fn files_beyond_limit(archive: &Path, place: &Path) -> Result<usize, String> {
    let file = fs::File::open(archive).map_err(|error| {
        format!(
            "The archive {} could not be read: {error}",
            archive.display()
        )
    })?;
    let zip = zip::ZipArchive::new(file)
        .map_err(|error| format!("The archive is not a zip archive: {error}"))?;
    let inside = place.to_string_lossy().encode_utf16().count() + 1;
    let names: Vec<String> = zip
        .file_names()
        .filter(|name| !name.ends_with('/'))
        .map(str::to_owned)
        .collect();
    let own = names
        .iter()
        .find_map(|name| name.split('/').next().map(str::to_owned))
        .unwrap_or_default();
    let lengths = names
        .iter()
        .map(|name| inside + name.encode_utf16().count() - own.encode_utf16().count() - 1);
    Ok(count_beyond_limit(lengths, WINDOWS_PATH_LIMIT))
}

/// Points the `current` link, checks the tool through it, and writes the
/// command.
fn finish(
    folder: &str,
    version: &str,
    location: &Location,
    command_dir: Option<&Path>,
    beyond_limit: usize,
) -> Result<Installed, String> {
    link(&location.current(), folder)?;
    let launcher = location.launcher();
    check(&launcher, FIRST_START_TIMEOUT).map_err(|error| {
        format!(
            "The command-line tool could not be used through {}: {error}",
            location.current().display()
        )
    })?;
    let (command, command_on_path) = write_command(&launcher, command_dir)?;
    Ok(Installed {
        version: version.to_string(),
        launcher,
        command,
        command_on_path,
        beyond_limit,
    })
}

/// Whether a launcher is a tool the application can use, and its version.
fn check(launcher: &Path, timeout: Duration) -> Result<String, String> {
    let cli = Cli::new(launcher);
    let answer = cli
        .json::<Value>(&["version", "--json"], timeout)
        .map_err(|error| {
            format!("It did not answer as the Crystal Lattice command-line tool: {error}")
        })?;
    let version = answer
        .get("version")
        .and_then(Value::as_str)
        .ok_or_else(|| "It did not tell its version.".to_string())?
        .to_string();
    match answer.get("layout").and_then(Value::as_str) {
        Some("python-runtime") => {}
        Some(other) => {
            return Err(format!(
                "It reports the {other} layout, not an installed runtime."
            ))
        }
        None => return Err("It did not tell how it is installed.".to_string()),
    }
    let listed = cli.json::<Value>(&["service", "list", "--json"], timeout);
    match listed {
        Ok(Value::Array(_)) => Ok(version),
        _ => Err(format!(
            "Version {version} has no `service` command, which this application needs."
        )),
    }
}

/// Makes `current` point at a version directory.
fn link(current: &Path, folder: &str) -> Result<(), String> {
    let name = format!("{CURRENT} -> {folder}");
    #[cfg(unix)]
    {
        let temporary = current.with_file_name(format!(".{CURRENT}.new"));
        let _ = fs::remove_file(&temporary);
        std::os::unix::fs::symlink(folder, &temporary)
            .map_err(|error| format!("The link {name} could not be made: {error}"))?;
        // Renaming over an existing link replaces it in one step. A real
        // directory of that name is left alone.
        match fs::rename(&temporary, current) {
            Ok(()) => Ok(()),
            Err(error) => {
                let _ = fs::remove_file(&temporary);
                Err(format!("The link {name} could not be made: {error}"))
            }
        }
    }
    #[cfg(windows)]
    {
        match fs::symlink_metadata(current) {
            Ok(meta) => {
                if !meta.file_type().is_symlink() && !junction::exists(current).unwrap_or(false) {
                    return Err(format!(
                        "{} exists and is not a link, so it was not touched.",
                        current.display()
                    ));
                }
                fs::remove_dir(current)
                    .map_err(|error| format!("The old link could not be removed: {error}"))?;
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(format!("The link {name} could not be read: {error}")),
        }
        junction::create(
            current.parent().unwrap_or(Path::new(".")).join(folder),
            current,
        )
        .map_err(|error| format!("The link {name} could not be made: {error}"))
    }
}

#[cfg(unix)]
fn extract(archive: &Path, destination: &Path) -> Result<(), String> {
    let status = Command::new("tar")
        .arg("-xzf")
        .arg(archive)
        .arg("-C")
        .arg(destination)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .map_err(|error| {
            format!("The archive could not be unpacked: tar could not be started: {error}")
        })?;
    if !status.success() {
        return Err(format!(
            "The archive could not be unpacked: tar ended with exit status {}.",
            status.code().unwrap_or(-1)
        ));
    }
    Ok(())
}

#[cfg(windows)]
fn extract(archive: &Path, destination: &Path) -> Result<(), String> {
    // The runtime's files lie up to 184 characters deep inside its bundle,
    // and Windows refuses paths beyond 260 characters unless long paths are
    // switched on for the machine, which is not the default. The zip
    // library writes them all the same, because Rust asks for each file by
    // its long form; Windows' own tar is three to five times faster, but
    // quietly leaves out what does not fit (measured: 9,385 files of
    // 28,583, with exit status 0). So tar is used only where it wrote every
    // file, and the library does the work otherwise; both are counted.
    let expected = zip_file_count(archive)?;
    if extract_with_tar(archive, destination, expected).is_ok() {
        return Ok(());
    }
    let _ = fs::remove_dir_all(destination);
    fs::create_dir_all(destination)
        .map_err(|error| format!("{} could not be created: {error}", destination.display()))?;
    extract_with_zip_library(archive, destination)?;
    let written = count_files(destination);
    if written != expected {
        return Err(format!(
            "The archive could not be unpacked completely: {written} of {expected} files were written. \
             Windows limits paths to 260 characters unless long paths are switched on for the machine \
             (LongPathsEnabled), and this one's account name makes the paths too long."
        ));
    }
    Ok(())
}

/// The files in a zip archive, not counting its folders.
#[cfg(windows)]
fn zip_file_count(archive: &Path) -> Result<usize, String> {
    let file = fs::File::open(archive).map_err(|error| {
        format!(
            "The archive {} could not be read: {error}",
            archive.display()
        )
    })?;
    let zip = zip::ZipArchive::new(file)
        .map_err(|error| format!("The archive is not a zip archive: {error}"))?;
    // Folders have entries of their own (3,042 of the 31,625 in one release);
    // only files are counted, on both sides.
    Ok(zip.file_names().filter(|name| !name.ends_with('/')).count())
}

/// Unpacks with Windows' own tar, and counts: complete, or not at all.
#[cfg(windows)]
fn extract_with_tar(archive: &Path, destination: &Path, expected: usize) -> Result<(), String> {
    let status = Command::new("tar")
        .arg("-xf")
        .arg(archive)
        .arg("-C")
        .arg(destination)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .map_err(|error| format!("tar could not be started: {error}"))?;
    if !status.success() {
        return Err(format!(
            "tar ended with exit status {}",
            status.code().unwrap_or(-1)
        ));
    }
    let written = count_files(destination);
    if written != expected {
        return Err(format!("tar wrote {written} of {expected} files"));
    }
    Ok(())
}

#[cfg(windows)]
fn count_files(directory: &Path) -> usize {
    let mut count = 0;
    let mut pending = vec![directory.to_path_buf()];
    while let Some(folder) = pending.pop() {
        let Ok(entries) = fs::read_dir(&folder) else {
            continue;
        };
        for entry in entries.flatten() {
            let Ok(kind) = entry.file_type() else {
                continue;
            };
            if kind.is_dir() {
                pending.push(entry.path());
            } else {
                count += 1;
            }
        }
    }
    count
}

#[cfg(windows)]
fn extract_with_zip_library(archive: &Path, destination: &Path) -> Result<(), String> {
    let file = fs::File::open(archive).map_err(|error| {
        format!(
            "The archive {} could not be read: {error}",
            archive.display()
        )
    })?;
    zip::ZipArchive::new(file)
        .map_err(|error| format!("The archive is not a zip archive: {error}"))?
        .extract(destination)
        .map_err(|error| format!("The archive could not be unpacked: {error}"))
}

/// The text of the `crystal-lattice` command, which goes through `current`.
pub fn command_shim(launcher: &Path) -> String {
    format!(
        "#!/usr/bin/env sh\nexec \"{}\" \"$@\"\n",
        launcher.display()
    )
}

/// The directory the `crystal-lattice` command goes to when none is given:
/// the directory of an installed command on `PATH`, then the user's own
/// command directories when they are on `PATH`, and otherwise
/// `~/.local/bin`, which is created.
pub fn select_command_dir() -> Result<PathBuf, String> {
    let home = std::env::var_os("HOME")
        .or_else(|| std::env::var_os("USERPROFILE"))
        .map(PathBuf::from)
        .ok_or_else(|| {
            "The home directory is not known, so there is no place for the command.".to_string()
        })?;
    if let Some(named) = std::env::var_os(COMMAND_DIR_ENV).filter(|value| !value.is_empty()) {
        return Ok(PathBuf::from(named));
    }
    let local = home.join(".local").join("bin");
    let user = home.join("bin");
    // An installed command is replaced where it is. A `crystal-lattice` that
    // is not an installed runtime, such as a development installation, is left
    // alone: the command goes to the user's directory instead.
    let mut names = vec!["crystal-lattice"];
    if cfg!(windows) {
        names.push("crystal-lattice.cmd");
    }
    for directory in std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default()) {
        for name in &names {
            let candidate = directory.join(name);
            if !candidate.is_file() || !directory_is_on_path(&directory) {
                continue;
            }
            let answer = Cli::new(&candidate).json::<Value>(&["version", "--json"], READ_TIMEOUT);
            if matches!(answer, Ok(ref value) if value.get("layout").and_then(Value::as_str) == Some("python-runtime"))
            {
                return Ok(directory);
            }
        }
    }
    if local.is_dir() && directory_is_on_path(&local) {
        return Ok(local);
    }
    if user.is_dir() && directory_is_on_path(&user) {
        return Ok(user);
    }
    // Created when it does not exist; the caller says that it is not on PATH.
    Ok(local)
}

/// Whether two paths name the same directory.
fn same_directory(one: &Path, other: &Path) -> bool {
    match (one.canonicalize(), other.canonicalize()) {
        (Ok(one), Ok(other)) => one == other,
        _ => one == other,
    }
}

/// Whether a directory is on `PATH`.
fn directory_is_on_path(directory: &Path) -> bool {
    std::env::var_os("PATH")
        .map(|path| std::env::split_paths(&path).any(|entry| same_directory(&entry, directory)))
        .unwrap_or(false)
}

/// Writes the `crystal-lattice` command, through the `current` link, where
/// the script installers write it.
fn write_command(
    launcher: &Path,
    command_dir: Option<&Path>,
) -> Result<(Option<PathBuf>, bool), String> {
    let directory = match command_dir {
        Some(directory) => directory.to_path_buf(),
        None => select_command_dir()?,
    };
    fs::create_dir_all(&directory)
        .map_err(|error| format!("{} could not be created: {error}", directory.display()))?;
    let command = directory.join("crystal-lattice");
    fs::write(&command, command_shim(launcher))
        .map_err(|error| format!("{} could not be written: {error}", command.display()))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&command, fs::Permissions::from_mode(0o755)).map_err(|error| {
            format!("{} could not be made runnable: {error}", command.display())
        })?;
    }
    #[cfg(windows)]
    {
        // What `cmd.exe` runs, next to the command for shells.
        let batch = directory.join("crystal-lattice.cmd");
        let native = launcher.to_string_lossy().replace('/', "\\");
        let text = format!("@echo off\r\ncall \"{native}\" %*\r\n");
        fs::write(&batch, text)
            .map_err(|error| format!("{} could not be written: {error}", batch.display()))?;
    }
    Ok((Some(command), directory_is_on_path(&directory)))
}

/// Chooses the TLS provider once per process.
///
/// `ring` is chosen although rustls marks it as deprecated for lacking
/// post-quantum algorithms: it builds from Rust and C alone, where the
/// default provider needs native tools that a Windows build machine may not
/// have. The one thing sent over this connection is a request for a file.
#[allow(deprecated)]
fn choose_tls_provider() {
    let _ = rustls::crypto::ring::default_provider().install_default();
}

/// The one download the application makes, with progress.
fn download(url: &str, destination: &Path, version: &str, report: Reporter) -> Result<(), String> {
    choose_tls_provider();
    let agent: ureq::Agent = ureq::Agent::config_builder()
        .timeout_connect(Some(Duration::from_secs(30)))
        .timeout_recv_response(Some(Duration::from_secs(30)))
        .timeout_recv_body(Some(Duration::from_secs(120)))
        .build()
        .into();
    let mut response = agent
        .get(url)
        .call()
        .map_err(|error| format!("The download failed: {error}"))?;
    let total = response
        .headers()
        .get("content-length")
        .and_then(|value| value.to_str().ok())
        .and_then(|text| text.trim().parse::<u64>().ok());
    let mut file = fs::File::create(destination)
        .map_err(|error| format!("{} could not be written: {error}", destination.display()))?;
    let mut reader = response.body_mut().with_config().limit(u64::MAX).reader();
    let mut buffer = vec![0u8; DOWNLOAD_CHUNK];
    let mut received = 0u64;
    let mut last_reported = 0u64;
    loop {
        let read = reader
            .read(&mut buffer)
            .map_err(|error| format!("The download broke off after {received} bytes: {error}"))?;
        if read == 0 {
            break;
        }
        file.write_all(&buffer[..read])
            .map_err(|error| format!("{} could not be written: {error}", destination.display()))?;
        received += read as u64;
        // Reported every four megabytes, and at the end.
        if received - last_reported >= 4 * 1024 * 1024 {
            last_reported = received;
            report(Progress::Downloading {
                version: version.to_string(),
                received,
                total,
            });
        }
    }
    report(Progress::Downloading {
        version: version.to_string(),
        received,
        total: total.or(Some(received)),
    });
    Ok(())
}

/// Reads a small text from the download domain.
fn fetch_text(url: &str) -> Result<String, String> {
    choose_tls_provider();
    let agent: ureq::Agent = ureq::Agent::config_builder()
        .timeout_connect(Some(Duration::from_secs(30)))
        .timeout_recv_response(Some(Duration::from_secs(30)))
        .timeout_recv_body(Some(Duration::from_secs(30)))
        .build()
        .into();
    let mut response = agent
        .get(url)
        .call()
        .map_err(|error| format!("The current release could not be read: {error}"))?;
    let mut text = String::new();
    response
        .body_mut()
        .with_config()
        .limit(64 * 1024)
        .reader()
        .read_to_string(&mut text)
        .map_err(|error| format!("The current release could not be read: {error}"))?;
    Ok(text)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scratch(name: &str) -> PathBuf {
        let dir =
            std::env::temp_dir().join(format!("cl-manage-setup-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    /// An archive that unpacks to a bundle whose launcher answers as a tool
    /// of `version`, with or without the `service` command, or not at all.
    #[cfg(unix)]
    fn archive(dir: &Path, stem: &str, version: &str, service: bool, answers: bool) -> PathBuf {
        use std::os::unix::fs::PermissionsExt;
        let source = dir.join("source");
        let bundle = source.join(stem);
        fs::create_dir_all(bundle.join("bin")).unwrap();
        let script = match answers {
            false => "#!/bin/sh\nexit 1\n".to_string(),
            true if service => format!(
                "#!/bin/sh\ncase \"$1\" in\n  version) printf '{{\"layout\":\"python-runtime\",\"version\":\"{version}\"}}\\n' ;;\n  service) printf '[]\\n' ;;\nesac\n"
            ),
            true => format!(
                "#!/bin/sh\ncase \"$1\" in\n  version) printf '{{\"layout\":\"python-runtime\",\"version\":\"{version}\"}}\\n' ;;\n  *) exit 2 ;;\nesac\n"
            ),
        };
        let launcher = bundle.join("bin").join("crystal-lattice");
        fs::write(&launcher, script).unwrap();
        fs::set_permissions(&launcher, fs::Permissions::from_mode(0o755)).unwrap();
        let path = dir.join(archive_name(stem, target().unwrap()));
        let packed = Command::new("tar")
            .arg("-czf")
            .arg(&path)
            .arg("-C")
            .arg(&source)
            .arg(stem)
            .status()
            .unwrap();
        assert!(packed.success());
        path
    }

    #[cfg(unix)]
    fn install_fake(
        dir: &Path,
        stem: &str,
        version: &str,
        service: bool,
        answers: bool,
    ) -> (Result<Installed, String>, Vec<Progress>) {
        let archive = archive(dir, stem, version, service, answers);
        let home = dir.join("home");
        let commands = dir.join("commands");
        let seen = std::sync::Mutex::new(Vec::new());
        let result = install(
            &Source::Bundled(archive),
            &Location::under(&home),
            Some(&commands),
            &|step| seen.lock().unwrap().push(step),
        );
        (result, seen.into_inner().unwrap())
    }

    const STEM: &str = "crystal-lattice-python-runtime-v9.9.9-darwin-arm64";

    /// The name of a released archive for the system the tests run on: the
    /// installation refuses an archive that was not built for it.
    fn stem_of_this_system() -> &'static str {
        match (cfg!(target_os = "macos"), cfg!(target_arch = "aarch64")) {
            (true, true) => STEM,
            (true, false) => "crystal-lattice-python-runtime-v9.9.9-darwin-amd64",
            (false, true) => "crystal-lattice-python-runtime-v9.9.9-linux-arm64",
            (false, false) => "crystal-lattice-python-runtime-v9.9.9-linux-amd64",
        }
    }

    #[test]
    fn the_installed_folder_has_its_own_short_name() {
        assert_eq!(folder_of(STEM), "v9.9.9-darwin-arm64");
        assert_eq!(folder_of("v1.0.0-windows-arm64"), "v1.0.0-windows-arm64");
        // The point of the name: shorter than the archive's by the length
        // of the product's prefix.
        assert_eq!(
            STEM.len() - folder_of(STEM).len(),
            ARCHIVE_PACKAGE.len() + 1
        );
    }

    fn archive_names_carry_their_version_and_their_system() {
        assert_eq!(
            archive_name(STEM, "darwin-arm64"),
            "crystal-lattice-python-runtime-v9.9.9-darwin-arm64.tar.gz"
        );
        assert_eq!(
            archive_name(
                "crystal-lattice-python-runtime-v1.0.0-windows-arm64",
                "windows-arm64"
            ),
            "crystal-lattice-python-runtime-v1.0.0-windows-arm64.zip"
        );
        for (name, wanted) in [
            (
                "crystal-lattice-python-runtime-v9.9.9-darwin-arm64.tar.gz",
                Some(STEM),
            ),
            (
                "crystal-lattice-python-runtime-v9.9.9-darwin-amd64.tar.gz",
                None,
            ),
            (
                "crystal-lattice-python-runtime-v9.9.9-windows-arm64.zip",
                None,
            ),
            (
                "crystal-lattice-python-runtime-v9.9.9-darwin-arm64.zip",
                None,
            ),
            ("notes.tar.gz", None),
        ] {
            assert_eq!(
                stem_from_archive_name(name, "darwin-arm64"),
                wanted.map(str::to_string),
                "{name}"
            );
        }
        assert_eq!(version_of(STEM, "darwin-arm64").as_deref(), Some("9.9.9"));
        assert_eq!(
            version_of(
                "crystal-lattice-python-runtime-v0.2.5-dev1-darwin-arm64",
                "darwin-arm64"
            )
            .as_deref(),
            Some("0.2.5-dev1")
        );
        // The system is two words; a version may hold hyphens of its own.
        assert_eq!(version_of(STEM, "darwin-amd64"), None);
        assert_eq!(version_of("something-else", "darwin-arm64"), None);
        assert_eq!(
            version_of(
                "crystal-lattice-python-runtime-v-darwin-arm64",
                "darwin-arm64"
            ),
            None
        );
    }

    #[test]
    fn the_release_tag_is_read_with_and_without_its_prefix() {
        assert_eq!(
            version_from_tag("crystal-lattice-cli-v0.2.5").as_deref(),
            Some("0.2.5")
        );
        assert_eq!(version_from_tag("v0.2.5\n").as_deref(), Some("0.2.5"));
        assert_eq!(version_from_tag("0.2.5").as_deref(), Some("0.2.5"));
        assert_eq!(version_from_tag(""), None);
        assert_eq!(version_from_tag("../../elsewhere"), None);
    }

    #[test]
    fn the_command_goes_through_the_current_link() {
        let launcher =
            Path::new("/home/me/.local/opt/crystal-lattice-cli/current/bin/crystal-lattice");
        assert_eq!(
            command_shim(launcher),
            "#!/usr/bin/env sh\nexec \"/home/me/.local/opt/crystal-lattice-cli/current/bin/crystal-lattice\" \"$@\"\n"
        );
    }

    #[test]
    fn the_location_is_the_installers_root_with_a_link() {
        let location = Location::under(Path::new("/home/me"));
        assert_eq!(
            location.root,
            Path::new("/home/me/.local/opt/crystal-lattice-cli")
        );
        assert_eq!(location.current(), location.root.join("current"));
        assert_eq!(
            location.staging_dir(&folder_of(STEM)),
            location.root.join(".v9.9.9-darwin-arm64.staging")
        );
        if !cfg!(windows) {
            assert_eq!(
                location.launcher(),
                location.root.join("current/bin/crystal-lattice")
            );
        }
    }

    #[test]
    fn files_at_or_beyond_the_limit_are_counted() {
        assert_eq!(
            count_beyond_limit([100, 259, 260, 261, 300].into_iter(), 260),
            3
        );
        assert_eq!(count_beyond_limit([259, 100].into_iter(), 260), 0);
        assert_eq!(count_beyond_limit(std::iter::empty(), 260), 0);
    }

    #[cfg(unix)]
    #[test]
    fn an_archive_is_installed_behind_the_current_link() {
        let dir = scratch("installed");
        let stem = stem_of_this_system();
        let (result, progress) = install_fake(&dir, stem, "9.9.9", true, true);
        let installed = result.unwrap();
        let location = Location::under(&dir.join("home"));
        assert_eq!(installed.version, "9.9.9");
        assert_eq!(installed.launcher, location.launcher());
        // Nowhere but a default Windows counts a file beyond the limit.
        assert_eq!(installed.beyond_limit, 0);
        // The link is relative, so the root can be moved as a whole.
        assert_eq!(
            fs::read_link(location.current()).unwrap(),
            PathBuf::from(folder_of(stem))
        );
        assert_eq!(check(&location.launcher(), READ_TIMEOUT).unwrap(), "9.9.9");
        let command = installed.command.unwrap();
        assert_eq!(command, dir.join("commands").join("crystal-lattice"));
        assert_eq!(
            fs::read_to_string(&command).unwrap(),
            command_shim(&location.launcher())
        );
        // Nothing is left over from unpacking.
        assert!(!location.staging_dir(&folder_of(stem)).exists());
        let steps: Vec<&str> = progress
            .iter()
            .map(|step| match step {
                Progress::Unpacking { .. } => "unpacking",
                Progress::Verifying { .. } => "verifying",
                Progress::Linking { .. } => "linking",
                Progress::Downloading { .. } => "downloading",
            })
            .collect();
        assert_eq!(steps, vec!["unpacking", "verifying", "linking"]);
        let _ = fs::remove_dir_all(dir);
    }

    #[cfg(unix)]
    #[test]
    fn an_archive_that_does_not_answer_changes_nothing() {
        let dir = scratch("silent");
        let stem = stem_of_this_system();
        let (result, _) = install_fake(&dir, stem, "9.9.9", true, false);
        let error = result.unwrap_err();
        assert!(error.contains("did not answer"), "{error}");
        assert!(
            error.contains("Nothing installed before was changed."),
            "{error}"
        );
        let location = Location::under(&dir.join("home"));
        assert!(!location.version_dir(&folder_of(stem)).exists());
        assert!(!location.current().exists());
        assert!(!dir.join("commands").exists(), "no command was written");
        let _ = fs::remove_dir_all(dir);
    }

    #[cfg(unix)]
    #[test]
    fn a_release_without_the_service_command_is_reported_and_not_used() {
        let dir = scratch("no-service");
        let stem = stem_of_this_system();
        let (result, _) = install_fake(&dir, stem, "0.2.4", false, true);
        let error = result.unwrap_err();
        assert!(error.contains("Version 0.2.4"), "{error}");
        assert!(error.contains("`service` command"), "{error}");
        let location = Location::under(&dir.join("home"));
        assert!(!location.version_dir(&folder_of(stem)).exists());
        assert!(!location.current().exists());
        let _ = fs::remove_dir_all(dir);
    }

    #[cfg(unix)]
    #[test]
    fn a_bundled_archive_for_another_system_is_refused() {
        let dir = scratch("other-system");
        let other = "crystal-lattice-python-runtime-v9.9.9-darwin-amd64";
        let archive = archive(&dir, other, "9.9.9", true, true);
        let error = install(
            &Source::Bundled(archive),
            &Location::under(&dir.join("home")),
            Some(&dir.join("commands")),
            &|_| {},
        )
        .unwrap_err();
        assert!(error.contains("was not built for this system"), "{error}");
        let _ = fs::remove_dir_all(dir);
    }

    #[cfg(unix)]
    #[test]
    fn a_version_that_is_there_and_answers_is_kept_and_a_broken_one_is_replaced() {
        let dir = scratch("same-version");
        let stem = stem_of_this_system();
        install_fake(&dir, stem, "9.9.9", true, true).0.unwrap();
        let location = Location::under(&dir.join("home"));
        // A service may be running from the directory: it is not touched.
        let marker = location.version_dir(&folder_of(stem)).join("in-use");
        fs::write(&marker, "started by a service").unwrap();
        let (again, progress) = install_fake(&dir, stem, "9.9.9", true, false);
        assert_eq!(again.unwrap().version, "9.9.9");
        assert!(marker.exists());
        assert_eq!(
            fs::read_link(location.current()).unwrap(),
            PathBuf::from(folder_of(stem))
        );
        assert!(progress.is_empty(), "nothing was unpacked");
        // A directory whose tool does not answer is a remnant; it is replaced.
        fs::write(location.launcher(), "#!/bin/sh\nexit 1\n").unwrap();
        let (replaced, _) = install_fake(&dir, stem, "9.9.9", true, true);
        assert_eq!(replaced.unwrap().version, "9.9.9");
        assert!(!marker.exists());
        assert_eq!(check(&location.launcher(), READ_TIMEOUT).unwrap(), "9.9.9");
        let _ = fs::remove_dir_all(dir);
    }
}
