//! Running the `crystal-lattice` command-line tool.
//!
//! The application runs the tool's launcher, exactly as a person does in a
//! terminal. The launcher exports the environment that `service install`
//! records for a service, so calling the interpreter directly is not an
//! equivalent substitute.
//!
//! Arguments are always passed as a list. The one place a command line is
//! built as text is a Windows batch launcher, which needs `cmd.exe`.

use std::{
    collections::BTreeMap,
    io::{BufRead, BufReader, Read},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{mpsc, Arc, Mutex},
    thread,
    time::{Duration, Instant},
};

use serde::de::DeserializeOwned;

/// Time for a command that only reads state.
pub const READ_TIMEOUT: Duration = Duration::from_secs(20);
/// Time for a command that stops or removes something.
pub const STOP_TIMEOUT: Duration = Duration::from_secs(120);
/// Time for a command that waits for a server. The command applies its own
/// limit; this one only guards against a command that never returns.
pub const START_TIMEOUT: Duration = Duration::from_secs(7200);

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;
#[cfg(windows)]
use std::os::windows::process::CommandExt;

/// The command-line tool, reached through its launcher.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Cli {
    /// `crystal-lattice` on macOS and Linux; `crystal-lattice.cmd` or
    /// `crystal-lattice.exe` on Windows.
    pub launcher: PathBuf,
    /// Environment variables added to what the application passes on. The
    /// application itself adds none; tests use them to keep a tool's writes
    /// out of the user's directories.
    pub env: BTreeMap<String, String>,
}

/// What a command printed, and how it ended.
#[derive(Debug)]
pub struct Output {
    pub success: bool,
    pub exit_code: Option<i32>,
    pub stdout: String,
    pub stderr: String,
}

/// A command that keeps running and hands out its output line by line.
#[derive(Debug)]
pub struct Stream {
    // Behind a lock: a channel's receiving end cannot be shared between
    // threads, and the application's state is shared.
    receiver: Mutex<mpsc::Receiver<String>>,
    child: Arc<Mutex<Child>>,
    errors: Arc<Mutex<String>>,
}

impl Stream {
    /// The next line of output, or `None` once the command has ended.
    pub fn next_line(&self) -> Option<String> {
        self.receiver
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .recv()
            .ok()
    }

    /// What the command wrote to stderr, for a diagnosis. It is complete
    /// once the command has ended.
    pub fn stderr(&self) -> String {
        self.errors
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .clone()
    }

    /// Stops the command the way Ctrl-C does, so that it gets to undo what it
    /// started; the sign-in cancels its attempt on that signal.
    pub fn interrupt(&self) {
        #[cfg(unix)]
        {
            let child = self.child.lock().unwrap_or_else(|error| error.into_inner());
            // SAFETY: a signal number and the child's own process id.
            unsafe {
                libc::kill(child.id() as libc::pid_t, libc::SIGINT);
            }
        }
        #[cfg(not(unix))]
        {
            let _ = self
                .child
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .kill();
        }
    }

    /// Ends the command at once.
    pub fn kill(&self) {
        let _ = self
            .child
            .lock()
            .unwrap_or_else(|error| error.into_inner())
            .kill();
    }
}

/// Why a command did not give what was asked for.
#[derive(Debug, PartialEq, Eq)]
pub enum CliError {
    /// The launcher could not be started.
    Launch(String),
    /// The command did not end in time and was ended by the application.
    TimedOut(Duration),
    /// The command ended without a readable answer.
    Failed {
        exit_code: Option<i32>,
        stdout: String,
        stderr: String,
    },
    /// The command printed something that is not the expected document.
    InvalidOutput(String),
    /// The document could not be read.
    Parse(String),
}

impl std::fmt::Display for CliError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            CliError::Launch(error) => write!(
                f,
                "The Crystal Lattice command-line tool could not be started: {error}"
            ),
            CliError::TimedOut(limit) => write!(
                f,
                "The Crystal Lattice command-line tool did not answer within {} seconds",
                limit.as_secs()
            ),
            CliError::Failed {
                exit_code,
                stdout,
                stderr,
            } => {
                let text = last_lines(stderr, 6);
                if !text.is_empty() {
                    return write!(f, "{text}");
                }
                let text = first_line(stdout);
                if !text.is_empty() {
                    return write!(f, "{text}");
                }
                match exit_code {
                    Some(code) => write!(
                        f,
                        "The Crystal Lattice command-line tool ended with exit status {code}"
                    ),
                    None => write!(
                        f,
                        "The Crystal Lattice command-line tool ended unexpectedly"
                    ),
                }
            }
            CliError::InvalidOutput(text) => {
                write!(
                    f,
                    "The Crystal Lattice command-line tool answered unexpectedly: {text}"
                )
            }
            CliError::Parse(error) => write!(
                f,
                "The answer of the Crystal Lattice command-line tool could not be read: {error}"
            ),
        }
    }
}

impl std::error::Error for CliError {}

/// The message is what the application shows.
impl From<CliError> for String {
    fn from(error: CliError) -> String {
        error.to_string()
    }
}

impl Cli {
    pub fn new(launcher: impl Into<PathBuf>) -> Self {
        Cli {
            launcher: launcher.into(),
            env: BTreeMap::new(),
        }
    }

    /// Runs the command and waits for it, for at most `timeout`.
    pub fn output(&self, args: &[&str], timeout: Duration) -> Result<Output, CliError> {
        let mut command = self.command(args);
        command
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(windows)]
        command.creation_flags(CREATE_NO_WINDOW);

        let mut child = command
            .spawn()
            .map_err(|error| CliError::Launch(format!("{}: {error}", self.launcher.display())))?;
        // Both pipes are drained while the command runs, so a command that
        // prints more than a pipe holds cannot block on a full one.
        let stdout = child.stdout.take();
        let stderr = child.stderr.take();
        let stdout_reader = thread::spawn(move || read_all(stdout));
        let stderr_reader = thread::spawn(move || read_all(stderr));
        let started = Instant::now();
        let status = loop {
            match child.try_wait() {
                Ok(Some(status)) => break status,
                Ok(None) => {}
                Err(error) => return Err(CliError::Launch(error.to_string())),
            }
            if started.elapsed() >= timeout {
                let _ = child.kill();
                let _ = child.wait();
                return Err(CliError::TimedOut(timeout));
            }
            thread::sleep(Duration::from_millis(20));
        };
        Ok(Output {
            success: status.success(),
            exit_code: status.code(),
            stdout: stdout_reader.join().unwrap_or_default(),
            stderr: stderr_reader.join().unwrap_or_default(),
        })
    }

    /// Runs the command and reads its answer as one JSON document.
    ///
    /// A command that reports a failure in its document still returns that
    /// document here: `crystal-lattice service` writes `success: false` and
    /// an `error` on stdout and exits non-zero.
    pub fn json<T: DeserializeOwned>(
        &self,
        args: &[&str],
        timeout: Duration,
    ) -> Result<T, CliError> {
        let output = self.output(args, timeout)?;
        let text = output.stdout.trim();
        // A tool that failed says why on its error output: a release that is
        // too old prints its usage, one that cannot start its parts prints
        // the last line of a traceback. A log line on its standard output
        // must not hide that.
        serde_json::from_str(text).map_err(|error| {
            if text.is_empty() || !output.success {
                CliError::Failed {
                    exit_code: output.exit_code,
                    stdout: output.stdout.clone(),
                    stderr: output.stderr.clone(),
                }
            } else {
                CliError::InvalidOutput(format!("{error}: {}", first_line(text)))
            }
        })
    }

    /// Starts the command and hands out what it prints, a line at a time,
    /// until it ends or is stopped.
    ///
    /// The sign-in is such a command: it prints a link and a code, then waits
    /// for the person to finish in the browser. `directory` is where the
    /// command runs; the tool looks for a configuration there first.
    pub fn stream(&self, args: &[&str], directory: Option<&Path>) -> Result<Stream, CliError> {
        let mut command = self.command(args);
        if let Some(directory) = directory {
            command.current_dir(directory);
        }
        command
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(windows)]
        command.creation_flags(CREATE_NO_WINDOW);

        let mut child = command
            .spawn()
            .map_err(|error| CliError::Launch(format!("{}: {error}", self.launcher.display())))?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| CliError::Launch("the command's output is not connected".into()))?;
        let stderr = child.stderr.take().ok_or_else(|| {
            CliError::Launch("the command's error output is not connected".into())
        })?;
        let child = Arc::new(Mutex::new(child));
        let errors = Arc::new(Mutex::new(String::new()));
        let (sender, receiver) = mpsc::channel();

        let waiter = Arc::clone(&child);
        thread::spawn(move || {
            for line in BufReader::new(stdout).lines() {
                let Ok(line) = line else { break };
                // A reader that is gone means nobody waits for this command.
                if sender.send(line).is_err() {
                    let _ = waiter.lock().map(|mut child| child.kill());
                    return;
                }
            }
            // The command closed its output; collect its end so that nothing
            // is left behind.
            let _ = waiter.lock().map(|mut child| {
                let _ = child.wait();
            });
        });
        let sink = Arc::clone(&errors);
        thread::spawn(move || {
            let mut stderr = stderr;
            if let Ok(mut text) = sink.lock() {
                let _ = stderr.read_to_string(&mut text);
            }
        });
        Ok(Stream {
            receiver: Mutex::new(receiver),
            child,
            errors,
        })
    }

    /// The command to run, with its arguments as a list.
    fn command(&self, args: &[&str]) -> Command {
        #[cfg(windows)]
        {
            let launcher = self.launcher.to_string_lossy().to_string();
            if is_batch_launcher(&launcher) {
                let mut command = Command::new(comspec());
                command.arg("/d").arg("/s").arg("/c");
                command.raw_arg(windows_batch_command_line(&launcher, args));
                // The caller's environment belongs to the tool whichever way
                // it is started: a batch launcher is a launcher too.
                command.envs(&self.env);
                return command;
            }
        }
        let mut command = Command::new(&self.launcher);
        command.args(args);
        command.envs(&self.env);
        command
    }
}

/// Whether a Windows launcher is a batch file, which only `cmd.exe` can run.
#[cfg(any(windows, test))]
fn is_batch_launcher(launcher: &str) -> bool {
    let lower = launcher.to_ascii_lowercase();
    lower.ends_with(".cmd") || lower.ends_with(".bat")
}

/// Where Windows keeps its command interpreter.
#[cfg(windows)]
fn comspec() -> std::ffi::OsString {
    std::env::var_os("ComSpec").unwrap_or_else(|| "cmd.exe".into())
}

/// The text `cmd.exe` is given after `/c` to run a batch launcher.
///
/// With `/s`, `cmd.exe` strips the first and the last quote of that text, so
/// the whole command line is wrapped in one more pair of quotes. Every
/// argument is in double quotes, where `cmd.exe` treats its special
/// characters as ordinary ones. A `%name%` pair is still expanded to a
/// variable there; Windows file names cannot contain a quote, and the other
/// arguments are the application's own.
#[cfg_attr(not(test), allow(dead_code))]
pub(crate) fn windows_batch_command_line(launcher: &str, args: &[&str]) -> String {
    let mut line = format!("\"{}", quote_for_cmd(launcher));
    for arg in args {
        line.push(' ');
        line.push_str(&quote_for_cmd(arg));
    }
    line.push('"');
    line
}

/// One argument between double quotes for `cmd.exe`.
#[cfg_attr(not(test), allow(dead_code))]
fn quote_for_cmd(arg: &str) -> String {
    format!("\"{}\"", arg.replace('"', "\\\""))
}

fn read_all(mut pipe: Option<impl Read>) -> String {
    let mut text = String::new();
    if let Some(pipe) = pipe.as_mut() {
        let mut bytes = Vec::new();
        let _ = pipe.read_to_end(&mut bytes);
        text = String::from_utf8_lossy(&bytes).into_owned();
    }
    text
}

fn first_line(text: &str) -> String {
    text.lines().next().unwrap_or_default().trim().to_string()
}

/// The last few lines of a command's output, without trailing whitespace.
fn last_lines(text: &str, count: usize) -> String {
    let lines: Vec<&str> = text.trim_end().lines().collect();
    let start = lines.len().saturating_sub(count);
    lines[start..].join("\n").trim().to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The text `cmd.exe /s /c` is given: the launcher and every argument
    /// between quotes, and the whole line wrapped in one more pair of quotes.
    fn expected_batch_line(launcher: &str, args: &[&str]) -> String {
        let mut line = format!("\"\"{}\"", launcher);
        for arg in args {
            line.push_str(&format!(" \"{}\"", arg));
        }
        line.push('"');
        line
    }

    #[test]
    fn batch_command_line_wraps_the_whole_line_in_quotes() {
        assert_eq!(
            windows_batch_command_line(
                r"C:\Users\Ann\bin\crystal-lattice.cmd",
                &["--json", "service", "list"]
            ),
            expected_batch_line(
                r"C:\Users\Ann\bin\crystal-lattice.cmd",
                &["--json", "service", "list"]
            )
        );
    }

    #[test]
    fn batch_command_line_keeps_spaces_and_cmd_characters_inside_quotes() {
        assert_eq!(
            windows_batch_command_line(
                r"C:\Tools\crystal-lattice.cmd",
                &["--project-dir", r"C:\Work & Home\proj"]
            ),
            expected_batch_line(
                r"C:\Tools\crystal-lattice.cmd",
                &["--project-dir", r"C:\Work & Home\proj"]
            )
        );
    }

    #[test]
    // A batch launcher on Windows, a script elsewhere: the environment the
    // caller set reaches the tool in both cases. (On Windows a batch
    // launcher is started through `cmd.exe`, and the environment was once
    // lost on that way.)
    fn the_callers_environment_reaches_the_tool_whichever_way_it_is_started() {
        let mut cli = Cli::new("crystal-lattice.cmd");
        cli.env.insert("CRYSTAL_A_NAME".into(), "a value".into());
        let command = cli.command(&["version", "--json"]);
        let names: Vec<std::ffi::OsString> = command
            .get_envs()
            .map(|(name, _)| name.to_os_string())
            .collect();
        assert!(
            names.iter().any(|name| name == "CRYSTAL_A_NAME"),
            "{names:?}"
        );
    }

    fn a_batch_launcher_is_told_apart_from_an_executable() {
        assert!(is_batch_launcher(r"C:\bin\crystal-lattice.cmd"));
        assert!(is_batch_launcher(r"c:\bin\CRYSTAL-LATTICE.BAT"));
        assert!(!is_batch_launcher(r"C:\bin\crystal-lattice.exe"));
        assert!(!is_batch_launcher("/usr/local/bin/crystal-lattice"));
    }

    #[test]
    fn a_failed_command_reports_what_it_printed() {
        let error = CliError::Failed {
            exit_code: Some(2),
            stdout: String::new(),
            stderr: "usage: crystal-lattice ...\ncrystal-lattice: error: port must be 0-65535\n"
                .into(),
        };
        assert_eq!(
            error.to_string(),
            "usage: crystal-lattice ...\ncrystal-lattice: error: port must be 0-65535"
        );
        let error = CliError::Failed {
            exit_code: Some(1),
            stdout: String::new(),
            stderr: String::new(),
        };
        assert_eq!(
            error.to_string(),
            "The Crystal Lattice command-line tool ended with exit status 1"
        );
    }

    // A tool that fails may leave a log line on its standard output. The
    // reason is on its error output and must be the message; a tool that
    // succeeds with something that is not a document is another matter.
    #[cfg(unix)]
    #[test]
    fn a_tool_that_fails_reports_its_error_output_not_its_log_line() {
        let directory = std::env::temp_dir().join(format!("clm-json-{}", std::process::id()));
        let _ = std::fs::create_dir_all(&directory);
        let failing = directory.join("fails.sh");
        std::fs::write(
            &failing,
            "#!/bin/sh\nprintf '%s\\n' '[agent_terminal_app] Using config: a log line'\nprintf '%s\\n' \"ModuleNotFoundError: No module named 'pywin32_bootstrap'\" >&2\nexit 1\n",
        )
        .unwrap();
        let odd = directory.join("odd.sh");
        std::fs::write(&odd, "#!/bin/sh\nprintf '%s\\n' 'just a line'\n").unwrap();
        {
            use std::os::unix::fs::PermissionsExt;
            for script in [&failing, &odd] {
                std::fs::set_permissions(script, std::fs::Permissions::from_mode(0o755)).unwrap();
            }
        }
        let error = Cli::new(&failing)
            .json::<serde_json::Value>(&["version", "--json"], READ_TIMEOUT)
            .unwrap_err()
            .to_string();
        assert!(
            error.contains("ModuleNotFoundError: No module named 'pywin32_bootstrap'"),
            "{error}"
        );
        let error = Cli::new(&odd)
            .json::<serde_json::Value>(&["version", "--json"], READ_TIMEOUT)
            .unwrap_err()
            .to_string();
        assert!(error.contains("answered unexpectedly"), "{error}");
        assert!(error.contains("just a line"), "{error}");
        let _ = std::fs::remove_dir_all(directory);
    }

    #[test]
    fn a_missing_launcher_is_reported() {
        let cli = Cli::new("/nonexistent-directory/crystal-lattice");
        let error = cli.output(&["--json"], Duration::from_secs(1)).unwrap_err();
        assert!(matches!(error, CliError::Launch(_)), "{error:?}");
        assert!(
            error.to_string().contains("could not be started"),
            "{error}"
        );
    }
}
