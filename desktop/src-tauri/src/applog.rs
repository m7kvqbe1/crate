use std::env;
use std::ffi::{OsStr, OsString};
use std::fs::{self, OpenOptions};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use chrono::Local;

use crate::lock;

pub const ROTATE_AFTER: u64 = 5 * 1024 * 1024;
const FILE_NAME: &str = "app.log";
const TIMESTAMP: &str = "%Y-%m-%d %H:%M:%S%.3f";

pub struct AppLog {
    path: PathBuf,
    limit: u64,
    writing: Mutex<()>,
}

impl AppLog {
    pub fn new(path: PathBuf, limit: u64) -> Self {
        Self { path, limit, writing: Mutex::new(()) }
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    pub fn write(&self, source: &str, text: &str) {
        let line = entry(&Local::now().format(TIMESTAMP).to_string(), source, text);
        if let Err(error) = self.append(&line) {
            eprintln!("Couldn't write to {}: {error}", self.path.display());
        }
    }

    fn append(&self, line: &str) -> io::Result<()> {
        let _writing = lock(&self.writing);
        self.rotate_if_full()?;
        if let Some(folder) = self.path.parent() {
            fs::create_dir_all(folder)?;
        }
        OpenOptions::new().create(true).append(true).open(&self.path)?.write_all(line.as_bytes())
    }

    fn rotate_if_full(&self) -> io::Result<()> {
        match fs::metadata(&self.path) {
            Ok(metadata) if metadata.len() > self.limit => fs::rename(&self.path, rotated(&self.path)),
            Err(error) if error.kind() != io::ErrorKind::NotFound => Err(error),
            _ => Ok(()),
        }
    }
}

pub fn entry(time: &str, source: &str, text: &str) -> String {
    format!("{time} {source:<6} {text}\n")
}

pub fn rotated(path: &Path) -> PathBuf {
    let mut name = path.as_os_str().to_owned();
    name.push(".1");
    PathBuf::from(name)
}

fn given(value: Option<&OsStr>) -> bool {
    value.is_some_and(|value| !value.is_empty())
}

pub fn move_old_home(crate_home: Option<&OsStr>, crate_sort_home: Option<&OsStr>, home: Option<&OsStr>) -> Option<PathBuf> {
    if given(crate_home) || given(crate_sort_home) {
        return None;
    }
    let home = PathBuf::from(home.filter(|value| !value.is_empty())?);
    let (old, new) = (home.join(".crate-sort"), home.join(".crate"));
    let unmoved = fs::symlink_metadata(&old).is_ok_and(|metadata| metadata.is_dir()) && fs::symlink_metadata(&new).is_err();
    (unmoved && fs::rename(&old, &new).is_ok()).then_some(new)
}

pub fn location(crate_home: Option<OsString>, crate_sort_home: Option<OsString>, home: Option<OsString>) -> PathBuf {
    let home = home.filter(|_| !given(crate_sort_home.as_deref()));
    let folder = crate_home
        .filter(|value| !value.is_empty())
        .map(PathBuf::from)
        .or_else(|| home.filter(|value| !value.is_empty()).map(|home| PathBuf::from(home).join(".crate")))
        .unwrap_or_else(env::temp_dir);
    folder.join(FILE_NAME)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn last_words(path: &Path) -> Vec<String> {
        let text = fs::read_to_string(path).unwrap_or_default();
        text.lines().filter_map(|line| line.rsplit(' ').next()).map(str::to_owned).collect()
    }

    #[test]
    fn writes_timestamped_lines_with_their_source() {
        assert_eq!(entry("2026-12-15 19:30:01.123", "shell", "Starting"), "2026-12-15 19:30:01.123 shell  Starting\n");
    }

    #[test]
    fn creates_the_folder_and_appends_each_line() {
        let folder = tempfile::tempdir().expect("temporary folder");
        let log = AppLog::new(folder.path().join("home").join(FILE_NAME), ROTATE_AFTER);
        log.write("shell", "Starting");
        log.write("server", "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)");
        let text = fs::read_to_string(log.path()).expect("log");
        assert_eq!(text.lines().count(), 2);
        assert!(text.ends_with(" server Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)\n"));
    }

    #[test]
    fn rotates_to_app_log_1_each_time_the_log_passes_its_limit() {
        let folder = tempfile::tempdir().expect("temporary folder");
        let log = AppLog::new(folder.path().join(FILE_NAME), 1);
        ["first", "second", "third"].iter().for_each(|text| log.write("server", text));
        assert_eq!(last_words(log.path()), ["third"]);
        assert_eq!(last_words(&rotated(log.path())), ["second"]);
    }

    #[test]
    fn rotates_only_once_the_log_is_past_five_megabytes() {
        let folder = tempfile::tempdir().expect("temporary folder");
        let log = AppLog::new(folder.path().join(FILE_NAME), ROTATE_AFTER);
        fs::write(log.path(), vec![b'.'; 5 * 1024 * 1024]).expect("a full log");
        log.write("shell", "filled");
        let before = rotated(log.path()).exists();
        log.write("shell", "rotated");
        assert!(!before);
        assert_eq!(last_words(log.path()), ["rotated"]);
        assert_eq!(fs::metadata(rotated(log.path())).map(|metadata| metadata.len() > ROTATE_AFTER).ok(), Some(true));
    }

    #[test]
    fn names_the_rotated_file_after_the_log() {
        assert_eq!(rotated(Path::new("/home/.crate/app.log")), PathBuf::from("/home/.crate/app.log.1"));
    }

    type Move = (&'static [&'static str], Option<&'static str>, Option<&'static str>, &'static [&'static str], bool);

    #[test]
    fn moves_the_library_from_crate_sort_to_crate_once() {
        let cases: [Move; 8] = [
            (&[".crate-sort"], None, None, &[".crate"], true),
            (&[".crate-sort", ".crate"], None, None, &[".crate", ".crate-sort"], false),
            (&[".crate-sort"], Some("/music/state"), None, &[".crate-sort"], false),
            (&[], None, None, &[], false),
            (&[".crate-sort"], None, Some("/music/scratch"), &[".crate-sort"], false),
            (&[".crate-sort"], Some(""), Some("/music/scratch"), &[".crate-sort"], false),
            (&[".crate-sort"], Some("/music/state"), Some("/music/scratch"), &[".crate-sort"], false),
            (&[".crate-sort"], None, Some(""), &[".crate"], true),
        ];
        for (before, chosen, old, after, moved) in cases {
            let home = tempfile::tempdir().expect("temporary folder");
            before.iter().for_each(|name| fs::create_dir(home.path().join(name)).expect("folder"));
            let result = move_old_home(chosen.map(OsStr::new), old.map(OsStr::new), Some(home.path().as_os_str()));
            let mut names: Vec<String> =
                fs::read_dir(home.path()).expect("home").flatten().map(|entry| entry.file_name().to_string_lossy().into_owned()).collect();
            names.sort();
            assert_eq!(names, after);
            assert_eq!(result, moved.then(|| home.path().join(".crate")));
        }
    }

    #[test]
    fn keeps_the_log_in_crate_home() {
        let chosen = location(Some("/music/state".into()), None, Some("/Users/dj".into()));
        let default = location(None, None, Some("/Users/dj".into()));
        let blank = location(Some("".into()), None, Some("/Users/dj".into()));
        assert_eq!(chosen, PathBuf::from("/music/state/app.log"));
        assert_eq!(default, PathBuf::from("/Users/dj/.crate/app.log"));
        assert_eq!(blank, default);
    }

    #[test]
    fn keeps_the_log_out_of_the_home_folder_while_only_crate_sort_home_is_set() {
        let cases = [
            (None, Some("/Users/dj/.crate-sort"), env::temp_dir().join(FILE_NAME)),
            (Some(""), Some("/music/scratch"), env::temp_dir().join(FILE_NAME)),
            (Some("/music/state"), Some("/music/scratch"), PathBuf::from("/music/state/app.log")),
            (None, Some(""), PathBuf::from("/Users/dj/.crate/app.log")),
        ];
        for (chosen, old, expected) in cases {
            assert_eq!(location(chosen.map(OsString::from), old.map(OsString::from), Some("/Users/dj".into())), expected);
        }
    }
}
