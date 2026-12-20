use std::collections::VecDeque;
use std::path::PathBuf;
use std::process::Command;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use crate::applog::AppLog;
use crate::boot::{Failure, Status};
use crate::launch::describe;
use crate::lock;
use crate::server::{self, Output, Server};

const RECENT_LINES: usize = 20;
const STREAMS: usize = 2;
const SHELL: &str = "shell";
const SERVER: &str = "server";

pub trait Screen: Send + Sync {
    fn show(&self, status: &Status);
}

pub type Launcher = Box<dyn Fn() -> Result<Command, Failure> + Send + Sync>;

#[derive(Clone, Copy, Debug)]
pub struct Timing {
    pub start: Duration,
    pub grace: Duration,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Phase {
    Starting,
    Up,
    GaveUp,
}

struct Running {
    attempt: u64,
    server: Server,
}

pub struct Shell {
    launcher: Launcher,
    timing: Timing,
    log: Arc<AppLog>,
    screen: Arc<dyn Screen>,
    running: Mutex<Option<Running>>,
    attempt: AtomicU64,
    recent: Mutex<VecDeque<String>>,
    quitting: AtomicBool,
}

impl Shell {
    pub fn new(launcher: Launcher, timing: Timing, log: Arc<AppLog>, screen: Arc<dyn Screen>) -> Self {
        Self {
            launcher,
            timing,
            log,
            screen,
            running: Mutex::new(None),
            attempt: AtomicU64::new(0),
            recent: Mutex::new(VecDeque::new()),
            quitting: AtomicBool::new(false),
        }
    }

    pub fn start(self: &Arc<Self>) {
        if self.quitting.load(Ordering::SeqCst) {
            return;
        }
        let attempt = self.attempt.fetch_add(1, Ordering::SeqCst) + 1;
        lock(&self.recent).clear();
        self.show(attempt, Status::starting("Starting Crate"));
        let shell = Arc::clone(self);
        let launched = thread::Builder::new().name("review-server".to_owned()).spawn(move || shell.launch(attempt));
        if let Err(error) = launched {
            self.fail(attempt, &Failure::Internal(error));
        }
    }

    pub fn restart(self: &Arc<Self>) {
        self.stop_running("Starting the engine again");
        self.start();
    }

    pub fn shut_down(&self) {
        if !self.quitting.swap(true, Ordering::SeqCst) {
            self.note("Crate is quitting");
        }
        self.stop_running("Stopping the engine");
    }

    pub fn note(&self, text: &str) {
        self.log.write(SHELL, text);
        self.remember(text);
    }

    fn launch(&self, attempt: u64) {
        match self.spawn(attempt) {
            Ok(Some(output)) => self.watch(attempt, &output),
            Ok(None) => {}
            Err(failure) => self.fail(attempt, &failure),
        }
    }

    fn spawn(&self, attempt: u64) -> Result<Option<Receiver<Output>>, Failure> {
        let command = (self.launcher)()?;
        self.note(&format!("Starting the engine: {}", describe(&command)));
        let program = PathBuf::from(command.get_program());
        let (sender, receiver) = mpsc::channel();
        let server = Server::start(command, &sender).map_err(|error| Failure::CantRun { program, error })?;
        self.note(&format!("The engine is running as process group {}", server.group()));
        Ok(self.adopt(attempt, server).then_some(receiver))
    }

    fn adopt(&self, attempt: u64, server: Server) -> bool {
        let mut running = lock(&self.running);
        if !self.is_current(attempt) {
            self.stop(server);
            return false;
        }
        if let Some(previous) = running.replace(Running { attempt, server }) {
            self.stop(previous.server);
        }
        true
    }

    fn watch(&self, attempt: u64, output: &Receiver<Output>) {
        let mut deadline = Instant::now() + self.timing.start;
        let mut phase = Phase::Starting;
        let mut open = STREAMS;
        let mut previous = String::new();
        while open > 0 {
            match next(output, phase, deadline) {
                Ok(Output::Stdout(line)) => {
                    deadline = renewed(deadline, &previous, &line, self.timing.start);
                    phase = self.heard(attempt, phase, &line, true);
                    previous = line;
                }
                Ok(Output::Stderr(line)) => {
                    deadline = renewed(deadline, &previous, &line, self.timing.start);
                    phase = self.heard(attempt, phase, &line, false);
                    previous = line;
                }
                Ok(Output::Closed) => open -= 1,
                Err(RecvTimeoutError::Timeout) => phase = self.give_up(attempt),
                Err(RecvTimeoutError::Disconnected) => break,
            }
        }
        self.ended(attempt, phase);
    }

    fn heard(&self, attempt: u64, phase: Phase, line: &str, stdout: bool) -> Phase {
        self.log.write(SERVER, line);
        if self.is_current(attempt) {
            self.remember(line);
        }
        match (phase, stdout.then(|| server::review_url(line)).flatten()) {
            (Phase::Starting, Some(url)) => {
                self.note(&format!("The engine is ready at {url}"));
                self.show(attempt, Status::Ready { url });
                Phase::Up
            }
            (Phase::Starting, None) if !line.trim().is_empty() => {
                self.show(attempt, Status::starting(line.trim()));
                Phase::Starting
            }
            (current, _) => current,
        }
    }

    fn give_up(&self, attempt: u64) -> Phase {
        if self.stop_attempt(attempt).is_some() {
            self.fail(attempt, &Failure::TimedOut(self.timing.start));
        }
        Phase::GaveUp
    }

    fn ended(&self, attempt: u64, phase: Phase) {
        if let Some(outcome) = self.stop_attempt(attempt) {
            self.fail(attempt, &Failure::Exited { ready: phase == Phase::Up, outcome });
        }
    }

    fn stop_attempt(&self, attempt: u64) -> Option<String> {
        let mut running = lock(&self.running);
        let matching = running.as_ref().is_some_and(|current| current.attempt == attempt);
        matching.then(|| running.take()).flatten().map(|current| self.stop(current.server))
    }

    pub fn stop_running(&self, reason: &str) {
        let mut running = lock(&self.running);
        if let Some(current) = running.take() {
            self.note(reason);
            self.stop(current.server);
        }
    }

    fn stop(&self, server: Server) -> String {
        match server.stop(self.timing.grace) {
            Ok(stopped) => {
                let outcome = stopped.outcome();
                self.note(&format!("The engine stopped ({outcome})"));
                outcome
            }
            Err(error) => {
                self.note(&format!("Couldn't stop the engine: {error}"));
                error.to_string()
            }
        }
    }

    fn fail(&self, attempt: u64, failure: &Failure) {
        self.log.write(SHELL, &failure.problem());
        let recent = self.recent_lines();
        self.show(attempt, Status::failed(failure, recent));
    }

    fn recent_lines(&self) -> Vec<String> {
        lock(&self.recent).iter().cloned().collect()
    }

    fn show(&self, attempt: u64, status: Status) {
        if self.is_current(attempt) {
            self.screen.show(&status);
        }
    }

    fn is_current(&self, attempt: u64) -> bool {
        !self.quitting.load(Ordering::SeqCst) && self.attempt.load(Ordering::SeqCst) == attempt
    }

    fn remember(&self, line: &str) {
        let mut recent = lock(&self.recent);
        recent.push_back(line.to_owned());
        while recent.len() > RECENT_LINES {
            recent.pop_front();
        }
    }
}

fn renewed(deadline: Instant, previous: &str, line: &str, quiet: Duration) -> Instant {
    if line == previous { deadline } else { Instant::now() + quiet }
}

fn next(output: &Receiver<Output>, phase: Phase, deadline: Instant) -> Result<Output, RecvTimeoutError> {
    match phase {
        Phase::Starting => output.recv_timeout(deadline.saturating_duration_since(Instant::now())),
        Phase::Up | Phase::GaveUp => output.recv().map_err(|_| RecvTimeoutError::Disconnected),
    }
}

#[cfg(test)]
mod tests {
    use std::fs;
    use std::os::unix::process::CommandExt;
    use std::process::Stdio;

    use super::*;
    use crate::applog;
    use crate::server::group_alive;

    const REVIEW_LINE: &str = "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)";

    #[derive(Default)]
    struct Recorder(Mutex<Vec<Status>>);

    impl Screen for Recorder {
        fn show(&self, status: &Status) {
            lock(&self.0).push(status.clone());
        }
    }

    impl Recorder {
        fn shown(&self) -> Vec<Status> {
            lock(&self.0).clone()
        }

        fn wait_until(&self, done: impl Fn(&[Status]) -> bool) -> Vec<Status> {
            let deadline = Instant::now() + Duration::from_secs(10);
            while !done(&self.shown()) && Instant::now() < deadline {
                thread::sleep(Duration::from_millis(20));
            }
            self.shown()
        }
    }

    struct Rig {
        shell: Arc<Shell>,
        screen: Arc<Recorder>,
        folder: tempfile::TempDir,
    }

    impl Rig {
        fn start(launcher: Launcher, start: Duration) -> Self {
            let folder = tempfile::tempdir().expect("temporary folder");
            let log = Arc::new(AppLog::new(folder.path().join("app.log"), applog::ROTATE_AFTER));
            let screen = Arc::new(Recorder::default());
            let timing = Timing { start, grace: Duration::from_secs(2) };
            let shell = Arc::new(Shell::new(launcher, timing, log, Arc::clone(&screen) as Arc<dyn Screen>));
            shell.start();
            Self { shell, screen, folder }
        }

        fn script(body: &'static str) -> Self {
            Self::start(script(body), Duration::from_secs(10))
        }

        fn log(&self) -> String {
            fs::read_to_string(self.folder.path().join("app.log")).unwrap_or_default()
        }

        fn groups(&self) -> Vec<libc::pid_t> {
            self.log().lines().filter_map(|line| line.split("process group ").nth(1)).filter_map(|pid| pid.trim().parse().ok()).collect()
        }
    }

    fn script(body: &'static str) -> Launcher {
        Box::new(move || {
            let mut command = Command::new("/bin/sh");
            command.args(["-c", body]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).process_group(0);
            Ok(command)
        })
    }

    fn ready(shown: &[Status]) -> usize {
        shown.iter().filter(|status| matches!(status, Status::Ready { .. })).count()
    }

    fn failure(shown: &[Status]) -> Option<(String, Vec<String>)> {
        shown.iter().find_map(|status| match status {
            Status::Failed { problem, log, .. } => Some((problem.clone(), log.clone())),
            _ => None,
        })
    }

    #[test]
    fn shows_progress_then_the_review_page_and_stops_the_server_on_quit() {
        let rig = Rig::script("echo 'Resolved 3 packages in 1ms'; echo 'Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)'; sleep 30");
        let shown = rig.screen.wait_until(|shown| ready(shown) == 1);
        rig.shell.shut_down();
        let url = tauri::Url::parse("http://127.0.0.1:4321/").expect("url");
        assert_eq!(shown.first(), Some(&Status::starting("Starting Crate")));
        assert!(shown.contains(&Status::starting("Resolved 3 packages in 1ms")));
        assert_eq!(shown.last(), Some(&Status::Ready { url }));
        assert_eq!(rig.screen.shown().len(), shown.len());
        assert_eq!(rig.groups().into_iter().map(group_alive).collect::<Vec<_>>(), [false]);
        let log = rig.log();
        assert!(log.contains(&format!("server {REVIEW_LINE}")));
        assert!(log.contains("shell  Starting the engine: /bin/sh -c"));
        assert!(log.contains("shell  The engine is ready at http://127.0.0.1:4321/"));
        assert!(log.contains("shell  Crate is quitting"));
        assert!(log.contains("shell  Stopping the engine"));
        assert!(log.contains("shell  The engine stopped (signal 15)"));
    }

    #[test]
    fn shows_the_last_lines_when_the_server_exits_before_it_is_ready() {
        let rig =
            Rig::script("echo 'Traceback (most recent call last):' >&2; echo 'ModuleNotFoundError: No module named crate' >&2; exit 3");
        let (problem, log) = failure(&rig.screen.wait_until(|shown| failure(shown).is_some())).expect("a failure");
        assert_eq!(problem, "Crate stopped before it was ready (exit code 3).");
        assert!(log.contains(&"ModuleNotFoundError: No module named crate".to_owned()));
        assert!(rig.log().contains("shell  Crate stopped before it was ready (exit code 3)."));
    }

    #[test]
    fn gives_up_and_stops_a_server_that_never_gets_ready() {
        let rig = Rig::start(script("echo 'still resolving'; sleep 30"), Duration::from_millis(300));
        let (problem, _) = failure(&rig.screen.wait_until(|shown| failure(shown).is_some())).expect("a failure");
        assert!(problem.starts_with("Crate went quiet for"));
        assert_eq!(rig.groups().into_iter().map(group_alive).collect::<Vec<_>>(), [false]);
    }

    #[test]
    fn keeps_waiting_while_a_first_launch_setup_keeps_reporting() {
        let rig = Rig::start(
            script(
                "for step in 1 2 3 4 5 6; do echo \"Setting up Crate: $step\"; sleep 0.15; done; echo 'Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)'; sleep 30",
            ),
            Duration::from_millis(500),
        );
        let shown = rig.screen.wait_until(|shown| ready(shown) == 1 || failure(shown).is_some());
        assert_eq!(failure(&shown), None);
        assert!(shown.contains(&Status::starting("Setting up Crate: 6")));
        rig.shell.shut_down();
    }

    #[test]
    fn gives_up_when_a_first_launch_setup_keeps_reporting_the_same_figure() {
        let rig = Rig::start(
            script("while :; do echo 'Setting up Crate: 412 MB downloaded so far'; sleep 0.1; done"),
            Duration::from_millis(500),
        );
        let shown = rig.screen.wait_until(|shown| failure(shown).is_some());
        let (problem, log) = failure(&shown).expect("a failure");
        assert!(problem.contains("went quiet"));
        assert!(log.contains(&"Setting up Crate: 412 MB downloaded so far".to_owned()));
        assert_eq!(rig.groups().into_iter().map(group_alive).collect::<Vec<_>>(), [false]);
    }

    #[test]
    fn goes_back_to_the_boot_page_when_the_server_dies_after_it_was_ready() {
        let rig = Rig::script("echo 'Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)'; sleep 0.2; echo 'Killed' >&2; exit 1");
        let shown = rig.screen.wait_until(|shown| failure(shown).is_some());
        let (problem, _) = failure(&shown).expect("a failure");
        assert_eq!(ready(&shown), 1);
        assert_eq!(problem, "Crate stopped unexpectedly (exit code 1).");
    }

    #[test]
    fn trying_again_replaces_the_server() {
        let rig = Rig::script("echo 'Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)'; sleep 30");
        rig.screen.wait_until(|shown| ready(shown) == 1);
        rig.shell.restart();
        rig.screen.wait_until(|shown| ready(shown) == 2);
        let alive_before_quitting: Vec<bool> = rig.groups().into_iter().map(group_alive).collect();
        rig.shell.shut_down();
        assert_eq!(alive_before_quitting, [false, true]);
        assert_eq!(rig.groups().into_iter().map(group_alive).collect::<Vec<_>>(), [false, false]);
        assert!(failure(&rig.screen.shown()).is_none());
        assert!(rig.log().contains("shell  Starting the engine again"));
    }

    #[test]
    fn stops_the_engine_without_a_failure_and_can_start_it_again() {
        let rig = Rig::script("echo 'Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)'; sleep 30");
        rig.screen.wait_until(|shown| ready(shown) == 1);
        rig.shell.stop_running("Stopping the engine to install Crate 1.19.0");
        let alive_after_stopping: Vec<bool> = rig.groups().into_iter().map(group_alive).collect();
        rig.shell.start();
        rig.screen.wait_until(|shown| ready(shown) == 2);
        rig.shell.shut_down();
        assert_eq!(alive_after_stopping, [false]);
        assert!(failure(&rig.screen.shown()).is_none());
        assert!(rig.log().contains("shell  Stopping the engine to install Crate 1.19.0"));
    }

    #[test]
    fn explains_when_it_cannot_launch() {
        let rig = Rig::start(Box::new(|| Err(Failure::NoUv)), Duration::from_secs(10));
        let (problem, _) = failure(&rig.screen.wait_until(|shown| failure(shown).is_some())).expect("a failure");
        assert_eq!(problem, "uv isn't installed, so Crate can't start.");
    }
}
