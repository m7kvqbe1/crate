use std::env;
use std::ffi::{OsStr, OsString};
use std::fs;
use std::io::Read;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

use crate::boot::Failure;

const REVIEW: [&str; 5] = ["crate", "review", "--port", "0", "--stop-with-stdin"];
const FIXED_UV: [&str; 2] = ["/opt/homebrew/bin/uv", "/usr/local/bin/uv"];
const PERSONAL_UV: [&str; 2] = [".local/bin/uv", ".cargo/bin/uv"];
const PREFERRED_PATH: [&str; 2] = ["/opt/homebrew/bin", "/usr/local/bin"];
const SYSTEM_PATH: [&str; 4] = ["/usr/bin", "/bin", "/usr/sbin", "/sbin"];
const FALLBACK_PATH: &str = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin";
const LOGIN_SHELL: &str = "/bin/zsh";
const SHELL: &str = "/bin/sh";
const ENGINE: [&str; 2] = ["engine", "start.sh"];
const SHELL_TIMEOUT: Duration = Duration::from_secs(10);
const SHELL_POLL: Duration = Duration::from_millis(50);

#[derive(Clone, Debug)]
pub struct Plan {
    pub engine: Option<PathBuf>,
    pub project: PathBuf,
    pub chosen_uv: Option<PathBuf>,
    pub home: Option<PathBuf>,
    pub path: Option<OsString>,
}

impl Plan {
    pub fn from_environment(resources: Option<PathBuf>) -> Self {
        Self {
            engine: resources.map(|folder| ENGINE.iter().fold(folder, |path, part| path.join(part))),
            project: set("CRATE_PROJECT").map_or_else(built_in_project, PathBuf::from),
            chosen_uv: set("CRATE_UV").map(PathBuf::from),
            home: set("HOME").map(PathBuf::from),
            path: env::var_os("PATH"),
        }
    }

    pub fn has_project(&self) -> bool {
        self.project.join("pyproject.toml").is_file()
    }

    pub fn uv_candidates(&self) -> Vec<PathBuf> {
        let personal = self.home.iter().flat_map(|home| PERSONAL_UV.iter().map(move |relative| home.join(relative)));
        self.chosen_uv.iter().cloned().chain(FIXED_UV.iter().map(PathBuf::from)).chain(personal).collect()
    }

    pub fn bundled_engine(&self) -> Option<&Path> {
        self.engine.as_deref().filter(|script| script.is_file())
    }

    pub fn command(&self, uv: &Path) -> Command {
        let mut command = Command::new(uv);
        command.arg("run").arg("--project").arg(&self.project).args(REVIEW).current_dir(&self.project);
        self.attach(command)
    }

    pub fn engine_command(&self, script: &Path) -> Command {
        let mut command = Command::new(SHELL);
        command.arg(script).current_dir(script.parent().unwrap_or(script));
        self.attach(command)
    }

    fn attach(&self, mut command: Command) -> Command {
        command
            .env("PATH", child_path(self.path.as_deref()))
            .env("PYTHONUNBUFFERED", "1")
            .env("PYTHONIOENCODING", "utf-8")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .process_group(0);
        command
    }

    pub fn review_command(&self) -> Result<Command, Failure> {
        if let Some(script) = self.bundled_engine() {
            return Ok(self.engine_command(script));
        }
        if !self.has_project() {
            return Err(Failure::NoProject(self.project.clone()));
        }
        let uv = find_uv(&self.uv_candidates(), is_executable, ask_login_shell).ok_or(Failure::NoUv)?;
        Ok(self.command(&uv))
    }
}

fn set(name: &str) -> Option<OsString> {
    env::var_os(name).filter(|value| !value.is_empty())
}

pub fn built_in_project() -> PathBuf {
    let manifest = Path::new(env!("CARGO_MANIFEST_DIR"));
    manifest.ancestors().nth(2).unwrap_or(manifest).to_path_buf()
}

pub fn find_uv(candidates: &[PathBuf], usable: impl Fn(&Path) -> bool, ask_shell: impl FnOnce() -> Option<PathBuf>) -> Option<PathBuf> {
    candidates.iter().find(|candidate| usable(candidate)).cloned().or_else(|| ask_shell().filter(|found| usable(found)))
}

pub fn is_executable(path: &Path) -> bool {
    fs::metadata(path).is_ok_and(|metadata| metadata.is_file() && metadata.permissions().mode() & 0o111 != 0)
}

fn ask_login_shell() -> Option<PathBuf> {
    let mut shell = Command::new(LOGIN_SHELL)
        .args(["-lc", "command -v uv"])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let deadline = Instant::now() + SHELL_TIMEOUT;
    while shell.try_wait().ok()?.is_none() {
        if Instant::now() >= deadline {
            let _ = shell.kill();
            let _ = shell.wait();
            return None;
        }
        thread::sleep(SHELL_POLL);
    }
    let mut answer = String::new();
    shell.stdout.take()?.read_to_string(&mut answer).ok()?;
    shell_answer(&answer)
}

pub fn shell_answer(answer: &str) -> Option<PathBuf> {
    answer.lines().map(str::trim).rfind(|line| line.starts_with('/')).map(PathBuf::from)
}

pub fn child_path(inherited: Option<&OsStr>) -> OsString {
    let inherited = inherited.map(env::split_paths).into_iter().flatten();
    let ordered = PREFERRED_PATH.iter().map(PathBuf::from).chain(inherited).chain(SYSTEM_PATH.iter().map(PathBuf::from));
    let unique = ordered.filter(|entry| !entry.as_os_str().is_empty()).fold(Vec::new(), |mut kept, entry| {
        if !kept.contains(&entry) {
            kept.push(entry);
        }
        kept
    });
    env::join_paths(unique).unwrap_or_else(|_| OsString::from(FALLBACK_PATH))
}

pub fn describe(command: &Command) -> String {
    let parts: Vec<_> = std::iter::once(command.get_program()).chain(command.get_args()).map(OsStr::to_string_lossy).collect();
    parts.join(" ")
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;
    use std::collections::HashMap;

    use super::*;

    fn plan(chosen_uv: Option<&str>) -> Plan {
        Plan {
            engine: None,
            project: PathBuf::from("/Users/dj/Projects/crate"),
            chosen_uv: chosen_uv.map(PathBuf::from),
            home: Some(PathBuf::from("/Users/dj")),
            path: Some(OsString::from("/usr/bin:/bin:/usr/sbin:/sbin")),
        }
    }

    fn installed(paths: &[&str]) -> impl Fn(&Path) -> bool {
        let installed: Vec<PathBuf> = paths.iter().map(PathBuf::from).collect();
        move |path| installed.iter().any(|found| found == path)
    }

    fn unasked() -> Option<PathBuf> {
        panic!("the login shell should not be asked")
    }

    #[test]
    fn looks_for_uv_in_crate_uv_then_homebrew_then_the_home_folder() {
        let expected = ["/opt/uv/uv", "/opt/homebrew/bin/uv", "/usr/local/bin/uv", "/Users/dj/.local/bin/uv", "/Users/dj/.cargo/bin/uv"];
        assert_eq!(plan(Some("/opt/uv/uv")).uv_candidates(), expected.map(PathBuf::from));
        assert_eq!(plan(None).uv_candidates(), expected[1..].iter().map(PathBuf::from).collect::<Vec<_>>());
    }

    #[test]
    fn takes_the_first_uv_that_is_installed() {
        let candidates = plan(Some("/opt/uv/uv")).uv_candidates();
        let cases = [
            (vec!["/opt/uv/uv", "/opt/homebrew/bin/uv"], "/opt/uv/uv"),
            (vec!["/Users/dj/.cargo/bin/uv", "/opt/homebrew/bin/uv"], "/opt/homebrew/bin/uv"),
            (vec!["/Users/dj/.cargo/bin/uv", "/Users/dj/.local/bin/uv"], "/Users/dj/.local/bin/uv"),
            (vec!["/Users/dj/.cargo/bin/uv"], "/Users/dj/.cargo/bin/uv"),
        ];
        for (paths, expected) in cases {
            assert_eq!(find_uv(&candidates, installed(&paths), unasked), Some(PathBuf::from(expected)));
        }
    }

    #[test]
    fn asks_a_login_shell_only_when_no_known_place_has_uv() {
        let asked = Cell::new(false);
        let ask = || {
            asked.set(true);
            Some(PathBuf::from("/nix/profile/bin/uv"))
        };
        let found = find_uv(&plan(None).uv_candidates(), installed(&["/nix/profile/bin/uv"]), ask);
        assert_eq!(found, Some(PathBuf::from("/nix/profile/bin/uv")));
        assert!(asked.get());
    }

    #[test]
    fn finds_nothing_when_the_shell_answer_is_not_installed_either() {
        let found = find_uv(&plan(None).uv_candidates(), installed(&[]), || Some(PathBuf::from("/gone/uv")));
        assert_eq!(found, None);
    }

    #[test]
    fn reads_the_path_from_a_noisy_login_shell() {
        assert_eq!(shell_answer("Welcome back\n/opt/homebrew/bin/uv\n"), Some(PathBuf::from("/opt/homebrew/bin/uv")));
        assert_eq!(shell_answer("uv not found\n"), None);
    }

    #[test]
    fn only_counts_executable_files_as_uv() {
        let folder = tempfile::tempdir().expect("temporary folder");
        let script = folder.path().join("uv");
        let plain = folder.path().join("notes.txt");
        fs::write(&script, "#!/bin/sh\n").expect("script");
        fs::write(&plain, "uv").expect("plain file");
        fs::set_permissions(&script, fs::Permissions::from_mode(0o755)).expect("permissions");
        assert_eq!([&script, &plain, &folder.path().to_path_buf()].map(|path| is_executable(path)), [true, false, false]);
    }

    #[test]
    fn puts_homebrew_first_on_the_child_path_and_keeps_the_system_folders() {
        let cases = [
            (Some("/usr/bin:/bin:/usr/sbin:/sbin"), "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"),
            (
                Some("/Users/dj/.cargo/bin:/opt/homebrew/bin:/usr/bin"),
                "/opt/homebrew/bin:/usr/local/bin:/Users/dj/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            ),
            (Some(""), "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"),
            (None, "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"),
        ];
        for (inherited, expected) in cases {
            assert_eq!(child_path(inherited.map(OsStr::new)), OsString::from(expected));
        }
    }

    #[test]
    fn runs_crate_review_through_uv_in_the_project() {
        let command = plan(None).command(Path::new("/opt/homebrew/bin/uv"));
        let arguments: Vec<_> = command.get_args().collect();
        let environment: HashMap<_, _> = command.get_envs().collect();
        assert_eq!(command.get_program(), "/opt/homebrew/bin/uv");
        assert_eq!(arguments, ["run", "--project", "/Users/dj/Projects/crate", "crate", "review", "--port", "0", "--stop-with-stdin"]);
        assert_eq!(command.get_current_dir(), Some(Path::new("/Users/dj/Projects/crate")));
        assert_eq!(environment[OsStr::new("PATH")], Some(OsStr::new("/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin")));
        assert_eq!(environment[OsStr::new("PYTHONUNBUFFERED")], Some(OsStr::new("1")));
        assert_eq!(environment[OsStr::new("PYTHONIOENCODING")], Some(OsStr::new("utf-8")));
    }

    #[test]
    fn describes_the_command_for_the_log() {
        let command = plan(None).command(Path::new("/opt/homebrew/bin/uv"));
        assert_eq!(
            describe(&command),
            "/opt/homebrew/bin/uv run --project /Users/dj/Projects/crate crate review --port 0 --stop-with-stdin"
        );
    }

    #[test]
    fn looks_for_the_engine_among_the_app_resources() {
        let plan = Plan::from_environment(Some(PathBuf::from("/Applications/Crate Dig.app/Contents/Resources")));
        assert_eq!(plan.engine, Some(PathBuf::from("/Applications/Crate Dig.app/Contents/Resources/engine/start.sh")));
    }

    #[test]
    fn runs_the_engine_the_app_carries() {
        let resources = tempfile::tempdir().expect("temporary folder");
        let script = resources.path().join("engine").join("start.sh");
        fs::create_dir(resources.path().join("engine")).expect("engine folder");
        fs::write(&script, "exit 0").expect("script");
        let command = Plan { engine: Some(script.clone()), ..plan(None) }.review_command().expect("a command");
        assert_eq!(command.get_program(), "/bin/sh");
        assert_eq!(command.get_args().collect::<Vec<_>>(), [script.as_os_str()]);
        assert_eq!(command.get_current_dir(), Some(resources.path().join("engine").as_path()));
    }

    #[test]
    fn runs_the_checkout_when_the_app_carries_no_engine() {
        let missing = Plan { engine: Some(PathBuf::from("/nowhere/engine/start.sh")), ..plan(None) };
        assert!(matches!(missing.review_command(), Err(Failure::NoProject(project)) if project == Path::new("/Users/dj/Projects/crate")));
    }

    #[test]
    fn refuses_to_start_without_the_crate_checkout() {
        let missing = Plan { project: PathBuf::from("/nowhere/crate"), ..plan(None) };
        assert!(matches!(missing.review_command(), Err(Failure::NoProject(project)) if project == Path::new("/nowhere/crate")));
    }

    #[test]
    fn finds_the_checkout_it_was_built_from() {
        assert!(built_in_project().join("desktop/src-tauri/Cargo.toml").is_file());
        assert!(Plan { project: built_in_project(), ..plan(None) }.has_project());
    }
}
