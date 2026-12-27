//! The icon in the notification area, the menu bar, or the system tray.

use tauri::{
    menu::{CheckMenuItem, IsMenuItem, Menu, MenuItem, PredefinedMenuItem, Submenu},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    AppHandle, Manager, Runtime,
};

use crate::state::{tooltip, Workspace};

pub const TRAY_ID: &str = "main";
pub const MENU_ADD: &str = "app:add";
pub const MENU_SHOW: &str = "app:show";
pub const MENU_QUIT: &str = "app:quit";
pub const MENU_SIGN_IN: &str = "app:sign-in";
pub const MENU_SETTINGS: &str = "app:settings";
pub const MENU_SETUP: &str = "app:setup";

/// The id of one action of one workspace in the menu.
pub fn item_id(name: &str, action: &str) -> String {
    format!("ws:{name}:{action}")
}

/// Reads a menu item's id back into a workspace and an action.
pub fn parse_item_id(id: &str) -> Option<(&str, &str)> {
    let rest = id.strip_prefix("ws:")?;
    let (name, action) = rest.rsplit_once(':')?;
    (!name.is_empty() && !action.is_empty()).then_some((name, action))
}

/// Creates the icon. Its menu is filled by the first refresh.
pub fn install(app: &AppHandle) -> tauri::Result<()> {
    let menu = build_menu(app, &[], true, false)?;
    TrayIconBuilder::with_id(TRAY_ID)
        .icon(icon_rgba())
        .icon_as_template(true)
        .tooltip("Crystal Lattice Manage")
        .menu(&menu)
        // On Windows and Linux the menu is a right click and the left click
        // opens the window. On macOS the click opens the menu.
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| crate::commands::menu_event(app, event.id().as_ref()))
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                crate::commands::show_window(tray.app_handle());
            }
        })
        .build(app)?;
    Ok(())
}

/// Brings the menu and the tooltip up to date.
pub fn update(
    app: &AppHandle,
    workspaces: &[Workspace],
    cli_available: bool,
    start_at_sign_in: bool,
) {
    let Some(tray) = app.tray_by_id(TRAY_ID) else {
        return;
    };
    match build_menu(app, workspaces, cli_available, start_at_sign_in) {
        Ok(menu) => {
            let _ = tray.set_menu(Some(menu));
        }
        Err(error) => eprintln!("The menu of Crystal Lattice Manage could not be built: {error}"),
    }
    let _ = tray.set_tooltip(Some(tooltip(workspaces)));
}

/// The menu: one entry per workspace, then the application's own actions.
fn build_menu<R: Runtime>(
    manager: &impl Manager<R>,
    workspaces: &[Workspace],
    cli_available: bool,
    start_at_sign_in: bool,
) -> tauri::Result<Menu<R>> {
    let mut items: Vec<Box<dyn IsMenuItem<R>>> = Vec::new();
    for workspace in workspaces {
        let mut actions: Vec<Box<dyn IsMenuItem<R>>> = Vec::new();
        for action in &workspace.actions {
            actions.push(Box::new(action_item(
                manager,
                &item_id(&workspace.name, action),
                action,
            )?));
        }
        let actions: Vec<&dyn IsMenuItem<R>> = actions.iter().map(Box::as_ref).collect();
        items.push(Box::new(Submenu::with_items(
            manager,
            &format!("{}    {}", workspace.name, workspace.text),
            true,
            &actions,
        )?));
    }
    if workspaces.is_empty() {
        items.push(Box::new(MenuItem::with_id(
            manager,
            "app:no-workspaces",
            "No workspaces yet",
            false,
            None::<&str>,
        )?));
    }
    if !cli_available {
        items.push(Box::new(MenuItem::with_id(
            manager,
            "app:no-cli",
            "Command-line tool not found",
            false,
            None::<&str>,
        )?));
        items.push(Box::new(MenuItem::with_id(
            manager,
            MENU_SETUP,
            "Set up…",
            true,
            None::<&str>,
        )?));
    }
    items.push(Box::new(PredefinedMenuItem::separator(manager)?));
    items.push(Box::new(MenuItem::with_id(
        manager,
        MENU_ADD,
        "Add workspace…",
        true,
        None::<&str>,
    )?));
    items.push(Box::new(MenuItem::with_id(
        manager,
        MENU_SHOW,
        "Show workspaces",
        true,
        None::<&str>,
    )?));
    items.push(Box::new(CheckMenuItem::with_id(
        manager,
        MENU_SIGN_IN,
        "Start at sign-in",
        true,
        start_at_sign_in,
        None::<&str>,
    )?));
    items.push(Box::new(MenuItem::with_id(
        manager,
        MENU_SETTINGS,
        "Settings…",
        true,
        None::<&str>,
    )?));
    items.push(Box::new(PredefinedMenuItem::separator(manager)?));
    items.push(Box::new(MenuItem::with_id(
        manager,
        MENU_QUIT,
        "Quit Crystal Lattice Manage",
        true,
        None::<&str>,
    )?));
    let items: Vec<&dyn IsMenuItem<R>> = items.iter().map(Box::as_ref).collect();
    Menu::with_items(manager, &items)
}

/// One action of a workspace, named as the user reads it.
fn action_item<R: Runtime>(
    manager: &impl Manager<R>,
    id: &str,
    action: &str,
) -> tauri::Result<MenuItem<R>> {
    let text = match action {
        "start" => "Start",
        "stop" => "Stop",
        "restart" => "Restart",
        "copy_address" => "Copy address",
        "logs" => "Logs",
        "connect" => "Connect…",
        "reinstall" => "Reinstall the service",
        "remove" => "Remove…",
        other => other,
    };
    MenuItem::with_id(manager, id, text, true, None::<&str>)
}

/// The icon: a ring with a dot, drawn in code in one color and transparency,
/// so that the system adapts it to a light or a dark bar.
pub fn icon_rgba() -> tauri::image::Image<'static> {
    const SIZE: u32 = 64;
    let center = SIZE as f32 / 2.0;
    let mut rgba = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE {
        for x in 0..SIZE {
            let dx = x as f32 + 0.5 - center;
            let dy = y as f32 + 0.5 - center;
            let distance = (dx * dx + dy * dy).sqrt();
            // Edges are softened over one pixel so the ring is not jagged.
            let ring = 22.0_f32 - (distance - 20.0_f32).abs();
            let dot = 6.5_f32 - distance;
            let coverage = ring.max(dot).clamp(0.0, 1.0);
            rgba.extend_from_slice(&[0, 0, 0, (coverage * 255.0).round() as u8]);
        }
    }
    tauri::image::Image::new_owned(rgba, SIZE, SIZE)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_workspace_item_id_round_trips() {
        let id = item_id("iocharts", "copy_address");
        assert_eq!(id, "ws:iocharts:copy_address");
        assert_eq!(parse_item_id(&id), Some(("iocharts", "copy_address")));
        assert_eq!(parse_item_id(MENU_SHOW), None);
        assert_eq!(parse_item_id("ws::stop"), None);
        assert_eq!(parse_item_id("ws:iocharts:"), None);
    }

    #[test]
    fn the_application_items_are_told_apart_from_workspace_items() {
        for id in [MENU_SETUP, MENU_SIGN_IN, MENU_SETTINGS, MENU_QUIT] {
            assert_eq!(parse_item_id(id), None);
        }
    }

    #[test]
    fn the_icon_has_the_size_it_declares_and_is_transparent_at_its_corners() {
        let icon = icon_rgba();
        assert_eq!(icon.rgba().len(), 64 * 64 * 4);
        assert_eq!(icon.rgba()[3], 0);
        assert_eq!(icon.width(), 64);
        assert_eq!(icon.height(), 64);
    }
}
