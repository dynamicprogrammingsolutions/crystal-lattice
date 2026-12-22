//! The application's own settings, kept apart from `.crystal`.

use std::{
    io,
    path::{Path, PathBuf},
};

use serde::{Deserialize, Serialize};

/// What the application remembers between launches.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Settings {
    /// The command-line tool the user chose, when they chose one.
    pub cli_path: Option<String>,
    /// Whether the first run was completed or skipped.
    pub first_run_done: bool,
    /// Whether the application opens at sign-in.
    pub start_at_sign_in: bool,
    /// Whether the application shows an icon in the Dock on macOS, in a
    /// build where the setting decides (the default build). Off until the
    /// user says.
    pub dock_icon: bool,
}

impl Settings {
    pub fn path(data_dir: &Path) -> PathBuf {
        data_dir.join("settings.json")
    }

    /// Loads the settings, or the defaults when there are none or they cannot
    /// be read.
    pub fn load(data_dir: &Path) -> Settings {
        let path = Self::path(data_dir);
        match std::fs::read_to_string(&path) {
            Ok(text) => serde_json::from_str(&text).unwrap_or_default(),
            Err(_) => Settings::default(),
        }
    }

    pub fn save(&self, data_dir: &Path) -> io::Result<()> {
        std::fs::create_dir_all(data_dir)?;
        let path = Self::path(data_dir);
        let temporary = path.with_extension("json.tmp");
        std::fs::write(
            &temporary,
            serde_json::to_string_pretty(self).unwrap_or_default(),
        )?;
        std::fs::rename(&temporary, &path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn data_dir(name: &str) -> PathBuf {
        let dir =
            std::env::temp_dir().join(format!("cl-manage-settings-{}-{name}", std::process::id()));
        std::fs::remove_dir_all(&dir).ok();
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn settings_round_trip_through_their_file() -> io::Result<()> {
        let dir = data_dir("round-trip");
        assert_eq!(Settings::load(&dir), Settings::default());
        let settings = Settings {
            cli_path: Some("/Users/me/bin/crystal-lattice".into()),
            first_run_done: true,
            start_at_sign_in: true,
            dock_icon: true,
        };
        settings.save(&dir)?;
        assert_eq!(Settings::load(&dir), settings);
        let text = std::fs::read_to_string(Settings::path(&dir))?;
        assert!(text.contains("\"cliPath\""), "{text}");
        assert!(text.contains("\"startAtSignIn\""), "{text}");
        assert!(text.contains("\"dockIcon\""), "{text}");
        std::fs::remove_dir_all(&dir)?;
        Ok(())
    }

    #[test]
    fn unreadable_settings_are_the_defaults() -> io::Result<()> {
        let dir = data_dir("unreadable");
        std::fs::write(Settings::path(&dir), "{not json")?;
        assert_eq!(Settings::load(&dir), Settings::default());
        // A file with a missing key keeps the key's default.
        std::fs::write(Settings::path(&dir), r#"{"firstRunDone": true}"#)?;
        assert_eq!(
            Settings::load(&dir),
            Settings {
                cli_path: None,
                first_run_done: true,
                start_at_sign_in: false,
                dock_icon: false,
            }
        );
        std::fs::remove_dir_all(&dir)?;
        Ok(())
    }
}
