use std::error::Error;
use std::ffi::OsStr;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

use tauri::webview::{PageLoadEvent, PageLoadPayload};
use tauri::{LogicalRect, LogicalSize, Url, WebviewWindow};

use crate::applog::AppLog;
use crate::boot::Status;
use crate::quitting::{Asked, Guard, Reply};
#[cfg(target_os = "macos")]
use crate::reveal;
use crate::shell::Screen;
use crate::zoom::{self, Geometry};
use crate::{lock, opener, quitting};

#[derive(Debug, PartialEq)]
pub enum Step {
    Render(Status),
    Open(Url),
}

pub struct MainWindow {
    window: WebviewWindow,
    smallest: LogicalSize<f64>,
    boot: Url,
    log: Arc<AppLog>,
    latest: Mutex<Status>,
    on_boot_page: AtomicBool,
    quitting: Guard,
    zoomed: Mutex<f64>,
}

impl MainWindow {
    pub fn new(window: WebviewWindow, smallest: LogicalSize<f64>, boot: Url, log: Arc<AppLog>) -> Self {
        Self {
            window,
            smallest,
            boot,
            log,
            latest: Mutex::new(Status::starting("Starting Crate")),
            on_boot_page: AtomicBool::new(true),
            quitting: Guard::default(),
            zoomed: Mutex::new(zoom::LEVELS[0]),
        }
    }

    pub fn page_loaded(&self, payload: &PageLoadPayload<'_>) {
        let on_boot_page = same_site(payload.url(), &self.boot);
        self.on_boot_page.store(on_boot_page, Ordering::SeqCst);
        match payload.event() {
            PageLoadEvent::Started => self.note(self.quitting.forget()),
            PageLoadEvent::Finished => self.log.write("shell", &format!("The window loaded {}", payload.url())),
        }
        let latest = lock(&self.latest).clone();
        if let Some(step) = after_page_load(payload.event(), on_boot_page, &latest, &self.boot) {
            self.take(&step);
        }
    }

    pub fn guard(&self, reason: Option<String>) {
        self.note(self.quitting.set(reason));
    }

    fn note(&self, line: Option<String>) {
        if let Some(line) = line {
            self.log.write("shell", &line);
        }
    }

    pub fn may_restart(&self) -> Result<(), String> {
        self.quitting.may_restart(self.on_boot_page.load(Ordering::SeqCst))
    }

    pub fn on_review_page(&self) -> bool {
        !self.on_boot_page.load(Ordering::SeqCst)
    }

    pub fn tell_page(&self, script: &str) {
        if let Err(error) = self.window.eval(script) {
            self.log.write("shell", &format!("Couldn't tell the review page: {error}"));
        }
    }

    pub fn ask_to_zoom(&self, step: zoom::Step) {
        if let Err(error) = self.window.eval(zoom::ask_page(step)) {
            self.log.write("shell", &format!("Couldn't ask the review page to zoom: {error}"));
        }
    }

    pub fn zoom(&self, asked: f64) -> Result<f64, String> {
        self.try_to_zoom(asked).map_err(|error| {
            self.log.write("shell", &format!("Couldn't zoom: {error}"));
            error.to_string()
        })
    }

    fn try_to_zoom(&self, asked: f64) -> Result<f64, Box<dyn Error>> {
        let scale = self.window.scale_factor()?;
        let area = self.window.current_monitor()?.map(|monitor| {
            let (work, scale) = (monitor.work_area(), monitor.scale_factor());
            LogicalRect { position: work.position.to_logical(scale), size: work.size.to_logical(scale) }
        });
        let geometry =
            Geometry { inner: self.window.inner_size()?.to_logical(scale), outer: self.window.outer_size()?.to_logical(scale), area };
        let plan = zoom::plan(asked, *lock(&self.zoomed), &geometry)?;
        if let Some(growth) = plan.growth {
            self.window.set_size(growth.size)?;
            self.window.set_position(growth.position)?;
        }
        self.window.set_min_size(Some(zoom::min_size(plan.level, self.smallest)))?;
        self.window.set_zoom(plan.level)?;
        *lock(&self.zoomed) = plan.level;
        self.log.write("shell", &zoom::report(asked, &plan));
        Ok(plan.level)
    }

    pub fn ask_before_quitting(&self, asked: Asked) -> Reply {
        quitting::reply(self.quitting.step(self.on_boot_page.load(Ordering::SeqCst)), || self.ask_to_quit(asked))
    }

    fn ask_to_quit(&self, asked: Asked) -> bool {
        #[cfg(target_os = "macos")]
        if asked == Asked::ByMacos
            && let Err(error) = reveal::without_activating(&self.window)
        {
            self.log.write("shell", &format!("Couldn't show the window to ask the review page: {error}"));
        }
        match self.window.eval(quitting::ask_page(asked)) {
            Ok(()) => {
                self.log.write("shell", "Asked the review page before quitting");
                true
            }
            Err(error) => {
                self.log.write("shell", &format!("Couldn't ask the review page before quitting: {error}"));
                false
            }
        }
    }

    fn take(&self, step: &Step) {
        if let Err(error) = self.try_to_take(step) {
            self.log.write("shell", &format!("Couldn't update the window: {error}"));
        }
    }

    fn try_to_take(&self, step: &Step) -> Result<(), Box<dyn Error>> {
        match step {
            Step::Render(status) => Ok(self.window.eval(format!("window.boot && window.boot.show({})", serde_json::to_string(status)?))?),
            Step::Open(url) => Ok(self.window.navigate(url.clone())?),
        }
    }
}

impl Screen for MainWindow {
    fn show(&self, status: &Status) {
        *lock(&self.latest) = status.clone();
        after_status(status, self.on_boot_page.load(Ordering::SeqCst), &self.boot).iter().for_each(|step| self.take(step));
    }
}

pub fn after_status(status: &Status, on_boot_page: bool, boot: &Url) -> Vec<Step> {
    let render = on_boot_page.then(|| Step::Render(status.clone()));
    let open = match status {
        Status::Ready { url } => Some(Step::Open(url.clone())),
        _ if !on_boot_page => Some(Step::Open(boot.clone())),
        _ => None,
    };
    render.into_iter().chain(open).collect()
}

pub fn after_page_load(event: PageLoadEvent, on_boot_page: bool, latest: &Status, boot: &Url) -> Option<Step> {
    match (event, on_boot_page, latest) {
        (PageLoadEvent::Finished, true, Status::Ready { url }) => Some(Step::Open(url.clone())),
        (PageLoadEvent::Finished, true, _) => Some(Step::Render(latest.clone())),
        (PageLoadEvent::Started, false, Status::Starting { .. } | Status::Failed { .. }) => Some(Step::Open(boot.clone())),
        _ => None,
    }
}

pub fn same_site(url: &Url, other: &Url) -> bool {
    url.scheme() == other.scheme() && url.host_str() == other.host_str() && url.port_or_known_default() == other.port_or_known_default()
}

pub fn open_in_browser(url: &Url, log: &AppLog) {
    let outcome = if browsable(url) {
        opener::open(OsStr::new(url.as_str())).map_or_else(
            |error| format!("Couldn't open {url} in the default browser: {error}"),
            |()| format!("Opened {url} in the default browser"),
        )
    } else {
        format!("Ignored a request to open {url} in a new window")
    };
    log.write("shell", &outcome);
}

pub fn browsable(url: &Url) -> bool {
    matches!(url.scheme(), "http" | "https")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn url(text: &str) -> Url {
        Url::parse(text).expect("url")
    }

    fn boot() -> Url {
        url("tauri://localhost")
    }

    fn ready() -> Status {
        Status::Ready { url: url("http://127.0.0.1:4321/") }
    }

    fn failed() -> Status {
        Status::Failed { problem: "Crate stopped unexpectedly (exit code 1).".to_owned(), advice: String::new(), log: Vec::new() }
    }

    #[test]
    fn shows_progress_on_the_boot_page() {
        let starting = Status::starting("Resolved 3 packages");
        assert_eq!(after_status(&starting, true, &boot()), [Step::Render(starting)]);
    }

    #[test]
    fn opens_the_review_page_once_the_server_is_ready() {
        assert_eq!(after_status(&ready(), true, &boot()), [Step::Render(ready()), Step::Open(url("http://127.0.0.1:4321/"))]);
    }

    #[test]
    fn goes_back_to_the_boot_page_to_show_a_failure_after_the_review_page_opened() {
        assert_eq!(after_status(&failed(), false, &boot()), [Step::Open(boot())]);
    }

    #[test]
    fn shows_the_latest_news_whenever_the_boot_page_finishes_loading() {
        assert_eq!(after_page_load(PageLoadEvent::Finished, true, &failed(), &boot()), Some(Step::Render(failed())));
        assert_eq!(after_page_load(PageLoadEvent::Started, true, &failed(), &boot()), None);
    }

    #[test]
    fn reopens_the_review_page_when_the_window_goes_back_to_the_boot_page() {
        assert_eq!(after_page_load(PageLoadEvent::Finished, true, &ready(), &boot()), Some(Step::Open(url("http://127.0.0.1:4321/"))));
        assert_eq!(after_page_load(PageLoadEvent::Started, true, &ready(), &boot()), None);
    }

    #[test]
    fn leaves_a_review_page_whose_server_has_gone() {
        assert_eq!(after_page_load(PageLoadEvent::Started, false, &failed(), &boot()), Some(Step::Open(boot())));
        assert_eq!(after_page_load(PageLoadEvent::Started, false, &ready(), &boot()), None);
        assert_eq!(after_page_load(PageLoadEvent::Finished, false, &ready(), &boot()), None);
    }

    #[test]
    fn hands_only_web_pages_to_the_default_browser() {
        let cases = [
            ("https://www.discogs.com/release/1", true),
            ("http://127.0.0.1:4321/files/tracklist.txt", true),
            ("file:///Applications/Calculator.app", false),
            ("mailto:dj@example.com", false),
            ("about:blank", false),
        ];
        for (page, expected) in cases {
            assert_eq!(browsable(&url(page)), expected, "{page}");
        }
    }

    #[test]
    fn recognises_the_boot_page_by_scheme_host_and_port() {
        let cases = [
            ("tauri://localhost/", "tauri://localhost", true),
            ("tauri://localhost/index.html", "tauri://localhost", true),
            ("http://127.0.0.1:4321/", "tauri://localhost", false),
            ("http://127.0.0.1:1430/", "http://127.0.0.1:1430", true),
            ("http://127.0.0.1:4321/", "http://127.0.0.1:1430", false),
        ];
        for (page, boot, expected) in cases {
            assert_eq!(same_site(&url(page), &url(boot)), expected, "{page} against {boot}");
        }
    }
}
