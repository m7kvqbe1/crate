mod applog;
mod boot;
mod downloads;
mod launch;
mod opener;
mod server;
mod shell;
mod signals;
mod window;

use std::env;
use std::error::Error;
use std::process;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::thread;
use std::time::Duration;

use tauri::webview::NewWindowResponse;
use tauri::{App, AppHandle, Manager, RunEvent, State, WebviewWindowBuilder};

use crate::applog::AppLog;
use crate::downloads::Downloads;
use crate::launch::Plan;
use crate::shell::{Shell, Timing};
use crate::window::MainWindow;

const TIMING: Timing = Timing { start: Duration::from_secs(180), grace: Duration::from_secs(3) };
const MAIN_WINDOW: &str = "main";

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
    log.write("shell", "The review page asked Crate Sort to quit");
    app.exit(0);
}

pub fn run() {
    let log = Arc::new(AppLog::new(applog::location(env::var_os("CRATE_SORT_HOME"), env::var_os("HOME")), applog::ROTATE_AFTER));
    let built = tauri::Builder::default()
        .manage(Arc::clone(&log))
        .invoke_handler(tauri::generate_handler![retry, open_log, quit])
        .setup(move |app| {
            open(app, &log);
            Ok(())
        })
        .build(tauri::generate_context!());
    match built {
        Ok(app) => app.run(stop_on_exit),
        Err(error) => {
            eprintln!("Crate Sort couldn't start: {error}");
            process::exit(1);
        }
    }
}

fn open(app: &App, log: &Arc<AppLog>) {
    log.write("shell", &format!("Crate Sort {} is starting", app.package_info().version));
    if let Err(error) = signals::quit_on_signals(app.handle().clone(), Arc::clone(log)) {
        log.write("shell", &format!("Couldn't listen for SIGTERM and SIGINT: {error}"));
    }
    if let Err(error) = start(app, log) {
        log.write("shell", &format!("Couldn't open the Crate Sort window: {error}"));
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
    let main = Arc::new(MainWindow::new(window, boot, Arc::clone(log)));
    app.manage(Arc::clone(&main));
    let plan = Plan::from_environment();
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
