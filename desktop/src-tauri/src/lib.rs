mod applog;
mod boot;
mod downloads;
mod launch;
mod new_version;
mod opener;
mod quitting;
#[cfg(target_os = "macos")]
mod reveal;
mod server;
mod shell;
mod signals;
#[cfg(target_os = "macos")]
mod terminate;
mod window;
mod zoom;

use std::env;
use std::error::Error;
use std::process;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::thread;
use std::time::Duration;

use tauri::menu::{IsMenuItem, Menu, MenuEvent, MenuItem, MenuItemKind, PredefinedMenuItem, Submenu};
use tauri::webview::NewWindowResponse;
use tauri::{App, AppHandle, LogicalSize, Manager, RunEvent, State, WebviewWindowBuilder, Window, WindowEvent, Wry};

use crate::applog::AppLog;
use crate::downloads::Downloads;
use crate::launch::Plan;
use crate::new_version::{NewVersions, News};
use crate::quitting::{Asked, QUIT_ITEM, Reply};
use crate::shell::{Shell, Timing};
use crate::window::MainWindow;

const TIMING: Timing = Timing { start: Duration::from_secs(180), grace: Duration::from_secs(3) };
const MAIN_WINDOW: &str = "main";
const QUIT_ITEM_MISSING: &str = if cfg!(target_os = "macos") {
    "Couldn't find the Quit menu item, so ⌘Q quits through macOS, like quitting from the Dock"
} else {
    "Couldn't find the Quit menu item, so ⌘Q quits without asking the review page first"
};
const VIEW_MENU_MISSING: &str = "Couldn't find the View menu, so zooming has no menu items or keys";
const APP_MENU_MISSING: &str = "Couldn't find the app menu, so checking for a new version has no menu item";

pub(crate) fn lock<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

#[tauri::command]
fn retry(shell: State<'_, Arc<Shell>>) -> Result<(), String> {
    let shell = Arc::clone(&shell);
    thread::Builder::new().name("retry".to_owned()).spawn(move || shell.restart()).map(drop).map_err(|error| error.to_string())
}

#[tauri::command]
fn open_log(log: State<'_, Arc<AppLog>>) -> Result<(), String> {
    opener::open(log.path().as_os_str()).map_err(|error| error.to_string())
}

#[tauri::command]
fn quit(app: AppHandle, log: State<'_, Arc<AppLog>>) {
    log.write("shell", "The review page asked Crate to quit");
    app.exit(0);
}

#[tauri::command]
fn guard(reason: Option<String>, main: State<'_, Arc<MainWindow>>) {
    main.guard(reason);
}

#[tauri::command]
fn zoom(level: f64, main: State<'_, Arc<MainWindow>>) -> Result<f64, String> {
    main.zoom(level)
}

#[tauri::command]
async fn new_version(versions: State<'_, Arc<NewVersions>>) -> Result<News, String> {
    Ok(versions.news())
}

#[tauri::command]
async fn new_version_check(app: AppHandle, versions: State<'_, Arc<NewVersions>>) -> Result<News, String> {
    Ok(versions.check(&app).await)
}

#[tauri::command]
async fn new_version_install(
    app: AppHandle,
    versions: State<'_, Arc<NewVersions>>,
    main: State<'_, Arc<MainWindow>>,
    shell: State<'_, Arc<Shell>>,
) -> Result<(), String> {
    versions.install(&app, &main, &shell).await
}

fn ask_page_first(app: &AppHandle, asked: Asked) -> Reply {
    app.try_state::<Arc<MainWindow>>().map_or(Reply::Now, |main| main.ask_before_quitting(asked))
}

fn on_menu(app: &AppHandle, event: MenuEvent) {
    let id = event.id().as_ref();
    if let Some(step) = zoom::step(id)
        && let Some(main) = app.try_state::<Arc<MainWindow>>()
    {
        main.ask_to_zoom(step);
    }
    if id == new_version::MENU_ITEM {
        new_version::check_from_menu(app);
    }
    if id == QUIT_ITEM && ask_page_first(app, Asked::InCrate) == Reply::Now {
        app.exit(0);
    }
}

fn on_window(window: &Window, event: &WindowEvent) {
    if let WindowEvent::CloseRequested { api, .. } = event
        && ask_page_first(window.app_handle(), Asked::InCrate) == Reply::Cancel
    {
        api.prevent_close();
    }
}

#[cfg(target_os = "macos")]
fn ask_page_when_macos_quits(app: &AppHandle, log: &Arc<AppLog>) {
    let (handle, quit_log) = (app.clone(), Arc::clone(log));
    let hooked = terminate::ask_first(move || {
        quit_log.write("shell", "macOS asked Crate to quit");
        let reply = ask_page_first(&handle, Asked::ByMacos);
        let decision = match reply {
            Reply::Now => "Quitting, as macOS asked",
            Reply::Cancel => "Cancelled the quit, so the review page can ask first",
        };
        quit_log.write("shell", decision);
        reply
    });
    if let Err(problem) = hooked {
        log.write("shell", &format!("Quitting from the Dock, AppleScript or a logout won't ask the review page first: {problem}"));
    }
}

fn app_menu(app: &AppHandle, log: &AppLog, new_versions: bool) -> tauri::Result<Menu<Wry>> {
    let menu = Menu::default(app)?;
    let swapped = match menu.items()?.first() {
        Some(MenuItemKind::Submenu(first)) => swap_quit(app, first)?,
        _ => false,
    };
    if !swapped {
        log.write("shell", QUIT_ITEM_MISSING);
    }
    if !add_zoom(app, &menu)? {
        log.write("shell", VIEW_MENU_MISSING);
    }
    if new_versions && !add_new_version(app, &menu)? {
        log.write("shell", APP_MENU_MISSING);
    }
    Ok(menu)
}

fn add_new_version(app: &AppHandle, menu: &Menu<Wry>) -> tauri::Result<bool> {
    let Some(MenuItemKind::Submenu(first)) = menu.items()?.into_iter().next() else {
        return Ok(false);
    };
    first.insert(&MenuItem::with_id(app, new_version::MENU_ITEM, new_version::MENU_TEXT, true, None::<&str>)?, 1)?;
    Ok(true)
}

fn add_zoom(app: &AppHandle, menu: &Menu<Wry>) -> tauri::Result<bool> {
    let found = menu.items()?.into_iter().find_map(|item| match item {
        MenuItemKind::Submenu(submenu) if submenu.text().is_ok_and(|text| text == "View") => Some(submenu),
        _ => None,
    });
    let Some(view) = found else {
        return Ok(false);
    };
    let items = zoom::ITEMS
        .iter()
        .map(|item| MenuItem::with_id(app, item.id, item.text, true, Some(item.accelerator)))
        .collect::<tauri::Result<Vec<_>>>()?;
    let separator = PredefinedMenuItem::separator(app)?;
    let entries: Vec<&dyn IsMenuItem<Wry>> = items.iter().map(|item| item as &dyn IsMenuItem<Wry>).chain([&separator as _]).collect();
    view.prepend_items(&entries)?;
    Ok(true)
}

fn swap_quit(app: &AppHandle, submenu: &Submenu<Wry>) -> tauri::Result<bool> {
    let found = submenu.items()?.into_iter().find_map(|item| match item {
        MenuItemKind::Predefined(predefined) if predefined.text().is_ok_and(|text| quitting::is_quit(&text)) => Some(predefined),
        _ => None,
    });
    let Some(predefined) = found else {
        return Ok(false);
    };
    submenu.remove(&predefined)?;
    submenu.append(&MenuItem::with_id(app, QUIT_ITEM, format!("Quit {}", app.package_info().name), true, Some("CmdOrCtrl+Q"))?)?;
    Ok(true)
}

pub fn run() {
    let (crate_home, crate_sort_home, home) = (env::var_os("CRATE_HOME"), env::var_os("CRATE_SORT_HOME"), env::var_os("HOME"));
    let moved = applog::move_old_home(crate_home.as_deref(), crate_sort_home.as_deref(), home.as_deref());
    let log = Arc::new(AppLog::new(applog::location(crate_home, home), applog::ROTATE_AFTER));
    if let Some(folder) = moved {
        log.write("shell", &format!("Moved the library from ~/.crate-sort to {}", folder.display()));
    }
    let context = tauri::generate_context!();
    let new_versions = new_version::configured(&context.config().plugins);
    let menu_log = Arc::clone(&log);
    let builder = tauri::Builder::default()
        .manage(Arc::clone(&log))
        .manage(Arc::new(NewVersions::new(new_versions, Arc::clone(&log))))
        .invoke_handler(tauri::generate_handler![retry, open_log, quit, guard, zoom, new_version, new_version_check, new_version_install])
        .menu(move |app| app_menu(app, &menu_log, new_versions))
        .on_menu_event(on_menu)
        .on_window_event(on_window)
        .setup(move |app| {
            open(app, &log);
            Ok(())
        });
    let built = if new_versions { builder.plugin(tauri_plugin_updater::Builder::new().build()) } else { builder }.build(context);
    match built {
        Ok(app) => app.run(stop_on_exit),
        Err(error) => {
            eprintln!("Crate couldn't start: {error}");
            process::exit(1);
        }
    }
}

fn open(app: &App, log: &Arc<AppLog>) {
    log.write("shell", &format!("Crate {} is starting", app.package_info().version));
    if let Err(error) = signals::quit_on_signals(app.handle().clone(), Arc::clone(log)) {
        log.write("shell", &format!("Couldn't listen for SIGTERM and SIGINT: {error}"));
    }
    #[cfg(target_os = "macos")]
    ask_page_when_macos_quits(app.handle(), log);
    if let Err(error) = start(app, log) {
        log.write("shell", &format!("Couldn't open the Crate window: {error}"));
        app.handle().exit(1);
    }
}

fn start(app: &App, log: &Arc<AppLog>) -> Result<(), Box<dyn Error>> {
    let config = app.config().app.windows.iter().find(|window| window.label == MAIN_WINDOW).ok_or("it isn't in tauri.conf.json")?;
    let downloads = Downloads::new(Arc::clone(log));
    let browser_log = Arc::clone(log);
    let window = WebviewWindowBuilder::from_config(app.handle(), config)?
        .on_page_load(|window, payload| {
            if let Some(main) = window.try_state::<Arc<MainWindow>>() {
                main.page_loaded(&payload);
            }
        })
        .on_download(move |_, event| downloads.handle(event))
        .on_new_window(move |url, _| {
            window::open_in_browser(&url, &browser_log);
            NewWindowResponse::Deny
        })
        .build()?;
    let boot = window.url()?;
    let smallest = LogicalSize::new(config.min_width.unwrap_or_default(), config.min_height.unwrap_or_default());
    let main = Arc::new(MainWindow::new(window, smallest, boot, Arc::clone(log)));
    app.manage(Arc::clone(&main));
    let plan = Plan::from_environment(app.path().resource_dir().ok());
    let shell = Arc::new(Shell::new(Box::new(move || plan.review_command()), TIMING, Arc::clone(log), main));
    app.manage(Arc::clone(&shell));
    shell.start();
    Ok(())
}

fn stop_on_exit(app: &AppHandle, event: RunEvent) {
    if let RunEvent::Exit = event
        && let Some(shell) = app.try_state::<Arc<Shell>>()
    {
        shell.shut_down();
    }
}
