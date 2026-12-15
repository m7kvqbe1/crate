use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use tauri::Url;
use tauri::webview::DownloadEvent;

use crate::applog::AppLog;
use crate::{lock, opener};

pub struct Downloads {
    log: Arc<AppLog>,
    saving: Mutex<HashMap<Url, PathBuf>>,
}

impl Downloads {
    pub fn new(log: Arc<AppLog>) -> Self {
        Self { log, saving: Mutex::new(HashMap::new()) }
    }

    pub fn handle(&self, event: DownloadEvent<'_>) -> bool {
        match event {
            DownloadEvent::Requested { url, destination } => self.started(url, destination.clone()),
            DownloadEvent::Finished { url, success, .. } => self.finished(&url, success).into_iter().for_each(|path| self.reveal(&path)),
            _ => {}
        }
        true
    }

    fn started(&self, url: Url, destination: PathBuf) {
        self.log.write("shell", &format!("Saving {url} to {}", destination.display()));
        lock(&self.saving).insert(url, destination);
    }

    fn finished(&self, url: &Url, success: bool) -> Option<PathBuf> {
        let destination = lock(&self.saving).remove(url);
        let saved = destination.filter(|_| success);
        let outcome = saved.as_ref().map_or_else(|| format!("Couldn't save {url}"), |path| format!("Saved {}", path.display()));
        self.log.write("shell", &outcome);
        saved
    }

    fn reveal(&self, path: &Path) {
        if let Err(error) = opener::reveal(path) {
            self.log.write("shell", &format!("Couldn't show {} in the Finder: {error}", path.display()));
        }
    }
}

#[cfg(test)]
mod tests {
    use std::fs;

    use super::*;
    use crate::applog;

    fn downloads() -> (Downloads, tempfile::TempDir) {
        let folder = tempfile::tempdir().expect("temporary folder");
        let log = Arc::new(AppLog::new(folder.path().join("app.log"), applog::ROTATE_AFTER));
        (Downloads::new(log), folder)
    }

    fn mix() -> Url {
        Url::parse("http://127.0.0.1:4321/files/mixes/warm-up/mix.mp3").expect("url")
    }

    #[test]
    fn shows_a_finished_download_where_it_was_saved() {
        let (downloads, folder) = downloads();
        downloads.started(mix(), PathBuf::from("/Users/dj/Downloads/Warm up.mp3"));
        assert_eq!(downloads.finished(&mix(), true), Some(PathBuf::from("/Users/dj/Downloads/Warm up.mp3")));
        let log = fs::read_to_string(folder.path().join("app.log")).unwrap_or_default();
        assert!(log.contains("shell  Saving http://127.0.0.1:4321/files/mixes/warm-up/mix.mp3 to /Users/dj/Downloads/Warm up.mp3"));
        assert!(log.contains("shell  Saved /Users/dj/Downloads/Warm up.mp3"));
    }

    #[test]
    fn only_logs_a_download_that_failed_or_was_never_started() {
        let (downloads, folder) = downloads();
        downloads.started(mix(), PathBuf::from("/Users/dj/Downloads/Warm up.mp3"));
        assert_eq!(downloads.finished(&mix(), false), None);
        assert_eq!(downloads.finished(&mix(), true), None);
        let log = fs::read_to_string(folder.path().join("app.log")).unwrap_or_default();
        assert_eq!(log.matches("Couldn't save http://127.0.0.1:4321/files/mixes/warm-up/mix.mp3").count(), 2);
    }
}
