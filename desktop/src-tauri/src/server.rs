use std::io::{self, BufRead, BufReader, Read};
use std::os::unix::process::ExitStatusExt;
use std::process::{Child, ChildStdin, Command, ExitStatus};
use std::sync::mpsc::Sender;
use std::thread;
use std::time::{Duration, Instant};

use tauri::Url;

const REVIEW_PAGE: &str = "Review page: ";
const POLL: Duration = Duration::from_millis(25);

#[derive(Debug, PartialEq)]
pub enum Output {
    Stdout(String),
    Stderr(String),
    Closed,
}

#[derive(Debug)]
pub struct Stopped {
    pub status: ExitStatus,
    pub forced: bool,
}

impl Stopped {
    pub fn outcome(&self) -> String {
        let ending = describe_status(self.status);
        if self.forced { format!("{ending}, killed after it ignored SIGTERM") } else { ending }
    }
}

pub struct Server {
    child: Child,
    group: libc::pid_t,
    _stdin: Option<ChildStdin>,
}

impl Server {
    pub fn start(mut command: Command, output: &Sender<Output>) -> io::Result<Self> {
        let mut child = command.spawn()?;
        let streams = (child.stdout.take(), child.stderr.take());
        let server = Self { group: child.id() as libc::pid_t, _stdin: child.stdin.take(), child };
        let forwarded = match streams {
            (Some(stdout), Some(stderr)) => {
                forward(stdout, Output::Stdout, output.clone()).and_then(|()| forward(stderr, Output::Stderr, output.clone()))
            }
            _ => Err(io::Error::other("the review server was started without output pipes")),
        };
        match forwarded {
            Ok(()) => Ok(server),
            Err(error) => {
                let _ = server.stop(Duration::ZERO);
                Err(error)
            }
        }
    }

    pub fn group(&self) -> libc::pid_t {
        self.group
    }

    pub fn stop(mut self, grace: Duration) -> io::Result<Stopped> {
        let ended = self.signal_and_wait(libc::SIGTERM, grace)?;
        if !ended {
            self.signal_and_wait(libc::SIGKILL, grace)?;
        }
        Ok(Stopped { status: self.child.wait()?, forced: !ended })
    }

    fn signal_and_wait(&mut self, number: libc::c_int, limit: Duration) -> io::Result<bool> {
        self.child.try_wait()?;
        signal_group(self.group, number)?;
        self.wait_for_group(limit)
    }

    fn wait_for_group(&mut self, limit: Duration) -> io::Result<bool> {
        let deadline = Instant::now() + limit;
        loop {
            self.child.try_wait()?;
            if !group_alive(self.group) {
                return Ok(true);
            }
            if Instant::now() >= deadline {
                return Ok(false);
            }
            thread::sleep(POLL);
        }
    }
}

fn forward<R: Read + Send + 'static>(stream: R, wrap: fn(String) -> Output, output: Sender<Output>) -> io::Result<()> {
    thread::Builder::new().name("server-output".to_owned()).spawn(move || {
        for bytes in BufReader::new(stream).split(b'\n').map_while(Result::ok) {
            if output.send(wrap(line_text(&bytes))).is_err() {
                return;
            }
        }
        let _ = output.send(Output::Closed);
    })?;
    Ok(())
}

pub fn line_text(bytes: &[u8]) -> String {
    String::from_utf8_lossy(bytes).trim_end().rsplit('\r').next().unwrap_or_default().to_owned()
}

pub fn review_url(line: &str) -> Option<Url> {
    let address = line.trim().strip_prefix(REVIEW_PAGE)?.split_whitespace().next()?;
    Url::parse(address).ok().filter(is_review_server)
}

fn is_review_server(url: &Url) -> bool {
    url.scheme() == "http" && url.host_str() == Some("127.0.0.1") && url.port().is_some_and(|port| port != 0)
}

pub fn describe_status(status: ExitStatus) -> String {
    match (status.code(), status.signal()) {
        (Some(code), _) => format!("exit code {code}"),
        (None, Some(signal)) => format!("signal {signal}"),
        _ => "no exit status".to_owned(),
    }
}

fn signal(group: libc::pid_t, number: libc::c_int) -> io::Result<()> {
    if unsafe { libc::killpg(group, number) } == 0 { Ok(()) } else { Err(io::Error::last_os_error()) }
}

fn signal_group(group: libc::pid_t, number: libc::c_int) -> io::Result<()> {
    match signal(group, number) {
        Err(error) if matches!(error.raw_os_error(), Some(libc::ESRCH | libc::EPERM)) => Ok(()),
        sent => sent,
    }
}

pub fn group_alive(group: libc::pid_t) -> bool {
    match signal(group, 0) {
        Ok(()) => true,
        Err(error) => error.raw_os_error() == Some(libc::EPERM),
    }
}

#[cfg(test)]
mod tests {
    use std::os::unix::process::CommandExt;
    use std::process::Stdio;
    use std::sync::mpsc::{self, Receiver};

    use super::*;

    fn shell(script: &str) -> Command {
        let mut command = Command::new("/bin/sh");
        command.args(["-c", script]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).process_group(0);
        command
    }

    fn started(script: &str) -> (Server, Receiver<Output>) {
        let (sender, receiver) = mpsc::channel();
        let server = Server::start(shell(script), &sender).expect("the script starts");
        assert_eq!(receiver.recv_timeout(Duration::from_secs(5)).ok(), Some(Output::Stdout("ready".to_owned())));
        (server, receiver)
    }

    #[test]
    fn finds_the_review_page_address() {
        let found = review_url("Review page: http://127.0.0.1:53211/  (Ctrl+C to stop)");
        assert_eq!(found.map(String::from), Some("http://127.0.0.1:53211/".to_owned()));
    }

    #[test]
    fn ignores_lines_that_are_not_the_review_page_on_this_machine() {
        let lines = [
            "Resolved 150 packages in 2ms",
            "Review page:",
            "Review page: soon",
            "Review page: https://127.0.0.1:53211/",
            "Review page: http://example.com:53211/",
            "Review page: http://localhost:53211/",
            "Review page: http://127.0.0.1/",
            "Review page: http://127.0.0.1:0/",
            "Old review page: http://127.0.0.1:53211/",
        ];
        for line in lines {
            assert_eq!(review_url(line), None, "{line}");
        }
    }

    #[test]
    fn keeps_the_last_part_of_a_line_that_redraws_itself() {
        assert_eq!(line_text(b"Downloading  10%\r Downloading  55%\r Downloading 100%\r\n"), " Downloading 100%");
        assert_eq!(line_text(b"  + torch==2.15.0"), "  + torch==2.15.0");
        assert_eq!(line_text(b"caf\xe9 \xe2\x80\xa6"), "caf\u{fffd} \u{2026}");
    }

    fn heard(receiver: &Receiver<Output>, count: usize) -> Vec<Output> {
        (0..count).map_while(|_| receiver.recv_timeout(Duration::from_secs(5)).ok()).collect()
    }

    #[test]
    fn forwards_each_line_and_says_when_both_streams_close() {
        let (sender, receiver) = mpsc::channel();
        let server = Server::start(shell("echo one; echo two >&2; echo three"), &sender).expect("the script starts");
        let heard = heard(&receiver, 5);
        let stopped = server.stop(Duration::from_secs(3)).expect("stops");
        let stdout: Vec<&Output> = heard.iter().filter(|output| matches!(output, Output::Stdout(_))).collect();
        assert_eq!(stdout, [&Output::Stdout("one".to_owned()), &Output::Stdout("three".to_owned())]);
        assert!(heard.contains(&Output::Stderr("two".to_owned())));
        assert_eq!(heard.iter().filter(|output| **output == Output::Closed).count(), 2);
        assert_eq!(stopped.outcome(), "exit code 0");
    }

    #[test]
    fn stopping_ends_every_process_in_the_group() {
        let (server, _output) = started("sleep 30 & sleep 30 & echo ready; wait");
        let group = server.group();
        let stopped = server.stop(Duration::from_secs(3)).expect("stops");
        assert!(!stopped.forced);
        assert!(!group_alive(group));
    }

    #[test]
    fn stopping_kills_a_group_that_ignores_sigterm() {
        let (server, _output) = started("trap '' TERM; sleep 30 & sleep 30 & echo ready; wait");
        let group = server.group();
        let stopped = server.stop(Duration::from_millis(300)).expect("stops");
        assert!(stopped.forced);
        assert_eq!(stopped.outcome(), "signal 9, killed after it ignored SIGTERM");
        assert!(!group_alive(group));
    }

    #[test]
    fn keeps_the_server_input_open_until_it_is_dropped() {
        let (server, output) = started("echo ready; cat; echo input closed");
        assert!(output.recv_timeout(Duration::from_millis(200)).is_err());
        drop(server);
        let lines: Vec<Output> = heard(&output, 3).into_iter().filter(|line| *line != Output::Closed).collect();
        assert_eq!(lines, [Output::Stdout("input closed".to_owned())]);
    }
}
