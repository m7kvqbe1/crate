use std::io;
use std::process;
use std::sync::Arc;
use std::thread;

use signal_hook::consts::{SIGHUP, SIGINT, SIGTERM};
use signal_hook::iterator::Signals;
use signal_hook::low_level::signal_name;
use tauri::AppHandle;

use crate::applog::AppLog;

pub fn quit_on_signals(app: AppHandle, log: Arc<AppLog>) -> io::Result<()> {
    let mut signals = Signals::new([SIGTERM, SIGINT, SIGHUP])?;
    thread::Builder::new().name("signals".to_owned()).spawn(move || {
        let mut received = signals.forever();
        if let Some(signal) = received.next() {
            log.write("shell", &format!("Received {}", name(signal)));
            app.exit(0);
        }
        if let Some(signal) = received.next() {
            log.write("shell", &format!("Received {} again, so quitting at once", name(signal)));
            process::exit(1);
        }
    })?;
    Ok(())
}

fn name(signal: i32) -> &'static str {
    signal_name(signal).unwrap_or("a signal")
}
