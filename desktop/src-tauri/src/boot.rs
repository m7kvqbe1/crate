use std::io;
use std::path::PathBuf;
use std::time::Duration;

use serde::Serialize;
use tauri::Url;

const INSTALL_UV: &str = "Install it from a terminal with

    brew install uv

or

    curl -LsSf https://astral.sh/uv/install.sh | sh

then press Try again.";
const MOVED_CHECKOUT: &str = "The app runs crate review from that checkout. \
    Move it back, or rebuild the app from where it is now with desktop/scripts/install.sh.";
const SLOW_START: &str = "Setting Crate up downloads its engine, which can stall on a slow connection. \
    Open the log to see how far it got, then press Try again.";
const STOPPED: &str = "Its last lines are below and the full output is in the log. Press Try again to start it again.";

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(tag = "phase", rename_all = "lowercase")]
pub enum Status {
    Starting { line: String },
    Ready { url: Url },
    Failed { problem: String, advice: String, log: Vec<String> },
}

impl Status {
    pub fn starting(line: &str) -> Self {
        Self::Starting { line: line.to_owned() }
    }

    pub fn failed(failure: &Failure, log: Vec<String>) -> Self {
        Self::Failed { problem: failure.problem(), advice: failure.advice(), log }
    }
}

#[derive(Debug)]
pub enum Failure {
    NoProject(PathBuf),
    NoUv,
    CantRun { program: PathBuf, error: io::Error },
    Internal(io::Error),
    TimedOut(Duration),
    Exited { ready: bool, outcome: String },
}

impl Failure {
    pub fn problem(&self) -> String {
        match self {
            Self::NoProject(project) => format!("Can't find the checkout at {}.", project.display()),
            Self::NoUv => "uv isn't installed, so the review server can't start.".to_owned(),
            Self::CantRun { program, error } => format!("Couldn't run {}: {error}.", program.display()),
            Self::Internal(error) => format!("Crate couldn't start a background task: {error}."),
            Self::TimedOut(limit) => format!("The review server went quiet for {} before it was ready.", spoken(*limit)),
            Self::Exited { ready: false, outcome } => format!("The review server stopped before it was ready ({outcome})."),
            Self::Exited { ready: true, outcome } => format!("The review server stopped unexpectedly ({outcome})."),
        }
    }

    pub fn advice(&self) -> String {
        let advice = match self {
            Self::NoProject(_) => MOVED_CHECKOUT,
            Self::NoUv => INSTALL_UV,
            Self::CantRun { .. } => "Check that uv runs in a terminal, then press Try again.",
            Self::Internal(_) => "Press Try again. If it keeps happening, quit and reopen Crate.",
            Self::TimedOut(_) => SLOW_START,
            Self::Exited { .. } => STOPPED,
        };
        advice.to_owned()
    }
}

pub fn spoken(limit: Duration) -> String {
    let seconds = limit.as_secs();
    if seconds >= 120 && seconds.is_multiple_of(60) { format!("{} minutes", seconds / 60) } else { format!("{seconds} seconds") }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::*;

    #[test]
    fn tells_the_boot_page_which_phase_it_is_in() {
        let ready = Status::Ready { url: Url::parse("http://127.0.0.1:4321/").expect("url") };
        let failed = Status::failed(&Failure::NoUv, vec!["Looking for uv".to_owned()]);
        let problem = "uv isn't installed, so the review server can't start.";
        assert_eq!(
            serde_json::to_value(Status::starting("Resolved 120 packages")).ok(),
            Some(json!({"phase": "starting", "line": "Resolved 120 packages"}))
        );
        assert_eq!(serde_json::to_value(ready).ok(), Some(json!({"phase": "ready", "url": "http://127.0.0.1:4321/"})));
        assert_eq!(
            serde_json::to_value(failed).ok(),
            Some(json!({"phase": "failed", "problem": problem, "advice": INSTALL_UV, "log": ["Looking for uv"]}))
        );
    }

    #[test]
    fn says_how_to_install_uv_when_it_is_missing() {
        assert!(Failure::NoUv.advice().contains("brew install uv"));
    }

    #[test]
    fn explains_why_the_server_stopped() {
        let early = Failure::Exited { ready: false, outcome: "exit code 2".to_owned() };
        let later = Failure::Exited { ready: true, outcome: "signal 9".to_owned() };
        assert_eq!(early.problem(), "The review server stopped before it was ready (exit code 2).");
        assert_eq!(later.problem(), "The review server stopped unexpectedly (signal 9).");
        assert_eq!(
            Failure::TimedOut(Duration::from_secs(180)).problem(),
            "The review server went quiet for 3 minutes before it was ready."
        );
    }

    #[test]
    fn advises_on_a_stall_without_assuming_a_first_setup() {
        let advice = Failure::TimedOut(Duration::from_secs(180)).advice();
        assert!(advice.contains("can stall on a slow connection"));
        assert!(!advice.contains("first time"));
    }

    #[test]
    fn speaks_whole_minutes_and_otherwise_seconds() {
        let cases = [(180, "3 minutes"), (90, "90 seconds"), (60, "60 seconds"), (5, "5 seconds")];
        for (seconds, expected) in cases {
            assert_eq!(spoken(Duration::from_secs(seconds)), expected);
        }
    }
}
