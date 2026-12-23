//! The Dock icon on macOS: one mode per build preset (INS-106).
//!
//! A build sets `CRYSTAL_LATTICE_MANAGE_DOCK_ICON` when the application is
//! compiled: `setting` (the default) for the management application alone,
//! where a setting decides and the icon is off until the user says; `desktop`
//! for a bundle with the desktop application, where the icon always shows and
//! a click opens that application by its bundle identifier, named by
//! `CRYSTAL_LATTICE_MANAGE_DESKTOP_BUNDLE_ID`.

use serde::{Deserialize, Serialize};
use tauri::AppHandle;

use crate::settings::Settings;

pub const MODE_ENV: &str = "CRYSTAL_LATTICE_MANAGE_DOCK_ICON";
pub const DESKTOP_BUNDLE_ID_ENV: &str = "CRYSTAL_LATTICE_MANAGE_DESKTOP_BUNDLE_ID";

/// What the Dock shows for this application.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "mode", rename_all = "camelCase")]
pub enum DockIcon {
    /// The management application alone: a setting decides; off until the
    /// user says.
    Setting,
    /// A bundle with the desktop application: the icon always shows, and a
    /// click opens that application.
    Desktop { bundle_id: &'static str },
}

impl DockIcon {
    /// The mode of this build. An unknown value is a mistake of the build,
    /// refused when the application starts rather than guessed.
    pub fn from_build() -> Result<Self, String> {
        Self::parse(
            option_env!("CRYSTAL_LATTICE_MANAGE_DOCK_ICON"),
            option_env!("CRYSTAL_LATTICE_MANAGE_DESKTOP_BUNDLE_ID"),
        )
    }

    pub fn parse(
        mode: Option<&'static str>,
        desktop_bundle_id: Option<&'static str>,
    ) -> Result<Self, String> {
        match mode {
            None | Some("setting") => Ok(Self::Setting),
            Some("desktop") => match desktop_bundle_id.filter(|id| !id.is_empty()) {
                Some(bundle_id) => Ok(Self::Desktop { bundle_id }),
                None => Err(format!(
                    "{MODE_ENV} is \"desktop\", and {DESKTOP_BUNDLE_ID_ENV} does not name the desktop application"
                )),
            },
            Some(other) => Err(format!(
                "{MODE_ENV} is {other:?}; it is \"setting\" or \"desktop\""
            )),
        }
    }

    /// Whether the Dock shows an icon, given the user's setting.
    pub fn shows(&self, settings: &Settings) -> bool {
        match self {
            Self::Setting => settings.dock_icon,
            Self::Desktop { .. } => true,
        }
    }

    /// Whether the setting decides on this system, so the window offers it.
    pub fn follows_setting(&self) -> bool {
        cfg!(target_os = "macos") && matches!(self, Self::Setting)
    }

    /// Makes the Dock what the mode and the setting say.
    pub fn apply(&self, app: &AppHandle, settings: &Settings) {
        #[cfg(target_os = "macos")]
        {
            let policy = if self.shows(settings) {
                tauri::ActivationPolicy::Regular
            } else {
                tauri::ActivationPolicy::Accessory
            };
            let _ = app.set_activation_policy(policy);
        }
        #[cfg(not(target_os = "macos"))]
        {
            let _ = (app, settings);
        }
    }
}

/// Opens the desktop application of a bundle.
pub fn open_desktop(bundle_id: &str) -> Result<(), String> {
    if bundle_id.is_empty() {
        return Err("The build does not name the desktop application".into());
    }
    #[cfg(target_os = "macos")]
    {
        // LaunchServices finds the application by its identifier; no Apple
        // Event is sent to any running application.
        let status = std::process::Command::new("open")
            .args(["-b", bundle_id])
            .status()
            .map_err(|error| format!("The desktop application could not be opened: {error}"))?;
        if status.success() {
            return Ok(());
        }
        return Err(format!(
            "The desktop application ({bundle_id}) could not be opened: {status}"
        ));
    }
    #[cfg(not(target_os = "macos"))]
    {
        let _ = bundle_id;
        Err("The desktop application is opened from the Dock on macOS only".into())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn without_a_build_variable_the_setting_decides() {
        assert_eq!(DockIcon::parse(None, None), Ok(DockIcon::Setting));
        assert_eq!(
            DockIcon::parse(Some("setting"), None),
            Ok(DockIcon::Setting)
        );
        let off = Settings::default();
        let on = Settings {
            dock_icon: true,
            ..Settings::default()
        };
        assert!(!DockIcon::Setting.shows(&off));
        assert!(DockIcon::Setting.shows(&on));
    }

    #[test]
    fn a_bundle_with_the_desktop_application_always_shows_the_icon() {
        let desktop = DockIcon::parse(Some("desktop"), Some("dev.crystallattice.control")).unwrap();
        assert_eq!(
            desktop,
            DockIcon::Desktop {
                bundle_id: "dev.crystallattice.control"
            }
        );
        assert!(desktop.shows(&Settings::default()));
        assert!(!desktop.follows_setting());
    }

    #[test]
    fn a_build_that_names_no_desktop_application_is_refused() {
        let error = DockIcon::parse(Some("desktop"), None).unwrap_err();
        assert!(error.contains(DESKTOP_BUNDLE_ID_ENV), "{error}");
        let error = DockIcon::parse(Some("desktop"), Some("")).unwrap_err();
        assert!(error.contains(DESKTOP_BUNDLE_ID_ENV), "{error}");
    }

    #[test]
    fn an_unknown_mode_is_refused_with_its_two_values() {
        let error = DockIcon::parse(Some("always"), None).unwrap_err();
        assert!(
            error.contains("\"always\"") && error.contains("\"setting\""),
            "{error}"
        );
    }
}
