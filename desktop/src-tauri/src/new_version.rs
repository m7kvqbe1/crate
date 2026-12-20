use std::env;
use std::ffi::OsStr;
use std::io;
use std::path::{Component, Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::{Arc, Mutex};

use semver::Version;
use serde::Serialize;
use serde_json::Value;
use tauri::async_runtime::{self, Mutex as AsyncMutex};
use tauri::utils::config::PluginConfig;
use tauri::{AppHandle, Manager};
use tauri_plugin_updater::{Error as UpdaterError, RemoteRelease, Update, UpdaterExt};

use crate::applog::AppLog;
use crate::lock;
use crate::shell::Shell;
use crate::window::MainWindow;

pub const MENU_ITEM: &str = "new-version";
pub const MENU_TEXT: &str = "Check for New Version…";
const SHELL: &str = "shell";
const BY_HAND: &str = "Try again later, or install the DMG by hand.";
const UNREACHABLE: &str = "Crate couldn't reach GitHub. Check the Mac is online, then try again.";
const OPEN: &str = "/usr/bin/open";
const OFF: &str = "This copy of Crate was built without a new-version key, so it can't install new versions.";
const NEWEST: &str = "Crate is already the newest version.";
const NOT_AN_APP: &str = "Crate can only install a new version when it runs as Crate.app.";
const TRANSLOCATED: &str = "macOS is running Crate from a temporary copy, so it can't install a new version. Move Crate to Applications, open it from there, then try again.";
const ELSEWHERE: &str = "Crate is running from a disk image or another disk, so it can't install a new version. Move Crate to Applications, open it from there, then try again.";

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(tag = "state", rename_all = "camelCase")]
pub enum News {
    Off,
    Unchecked,
    Latest { version: String },
    Available { version: String, notes: Option<String>, blocked: Option<String> },
    Failed { problem: String },
}

struct Found<U = Update> {
    update: U,
    archive: Option<Vec<u8>>,
}

trait Offered {
    fn offer(&self) -> [&str; 3];
}

impl Offered for Update {
    fn offer(&self) -> [&str; 3] {
        [&self.version, self.download_url.as_str(), &self.signature]
    }
}

fn refound<U: Offered>(kept: Option<Found<U>>, update: U) -> Found<U> {
    let archive = kept.filter(|kept| kept.update.offer() == update.offer()).and_then(|kept| kept.archive);
    Found { update, archive }
}

pub struct NewVersions {
    configured: bool,
    log: Arc<AppLog>,
    news: Mutex<News>,
    found: AsyncMutex<Option<Found>>,
}

impl NewVersions {
    pub fn new(configured: bool, log: Arc<AppLog>) -> Self {
        let news = if configured { News::Unchecked } else { News::Off };
        Self { configured, log, news: Mutex::new(news), found: AsyncMutex::new(None) }
    }

    pub fn news(&self) -> News {
        lock(&self.news).clone()
    }

    pub async fn check(&self, app: &AppHandle) -> News {
        if !self.configured {
            return News::Off;
        }
        let mut found = self.found.lock().await;
        let news = self.look(app, &mut found).await.unwrap_or_else(|problem| News::Failed { problem });
        self.log.write(SHELL, &report(&news));
        if !matches!(news, News::Failed { .. }) {
            *lock(&self.news) = news.clone();
        }
        news
    }

    async fn look(&self, app: &AppHandle, found: &mut Option<Found>) -> Result<News, String> {
        self.log.write(SHELL, "Checking for a new version");
        let offered = app
            .updater_builder()
            .version_comparator(offers_newer)
            .build()
            .map_err(|error| checking(&error))?
            .check()
            .await
            .map_err(|error| checking(&error))?;
        let Some(update) = offered else {
            *found = None;
            return Ok(News::Latest { version: app.package_info().version.to_string() });
        };
        let news = News::Available { version: update.version.clone(), notes: update.body.clone(), blocked: blocked(env::current_exe()) };
        *found = Some(refound(found.take(), update));
        Ok(news)
    }

    pub async fn install(&self, app: &AppHandle, main: &MainWindow, shell: &Arc<Shell>) -> Result<(), String> {
        let installed = self.try_to_install(app, main, shell).await;
        if let Err(problem) = &installed {
            self.log.write(SHELL, problem);
        }
        installed
    }

    async fn try_to_install(&self, app: &AppHandle, main: &MainWindow, shell: &Arc<Shell>) -> Result<(), String> {
        if !self.configured {
            return Err(OFF.to_owned());
        }
        let bundle = app_bundle(env::current_exe())?;
        main.may_restart()?;
        let mut found = self.found.lock().await;
        if found.is_none() {
            self.look(app, &mut found).await?;
        }
        let chosen = found.as_mut().ok_or(NEWEST)?;
        let archive = match chosen.archive.take() {
            Some(archive) => archive,
            None => match self.download(&chosen.update).await {
                Ok(archive) => archive,
                Err(problem) => {
                    *found = None;
                    return Err(problem);
                }
            },
        };
        if let Err(refusal) = main.may_restart() {
            chosen.archive = Some(archive);
            return Err(refusal);
        }
        let (update, version) = (chosen.update.clone(), chosen.update.version.clone());
        let stopping = Arc::clone(shell);
        let reason = format!("Stopping the engine to install Crate {version}");
        async_runtime::spawn_blocking(move || stopping.stop_running(&reason)).await.map_err(|error| error.to_string())?;
        self.log.write(SHELL, &format!("Installing Crate {version}"));
        let swapped = async_runtime::spawn_blocking(move || update.install(archive).map_err(|error| error.to_string()))
            .await
            .map_err(|error| error.to_string())
            .flatten();
        if let Err(error) = swapped {
            shell.start();
            return Err(self.fail(format!("Couldn't install Crate {version}: {error}")));
        }
        self.log.write(SHELL, &format!("Installed Crate {version}, so Crate is opening it"));
        if let Err(error) = relaunch(&bundle) {
            self.log.write(
                SHELL,
                &format!("Installed Crate {version}, but couldn't open it ({error}), so Crate is quitting. Open Crate again."),
            );
        }
        app.exit(0);
        Ok(())
    }

    fn fail(&self, problem: String) -> String {
        *lock(&self.news) = News::Failed { problem: problem.clone() };
        problem
    }

    async fn download(&self, update: &Update) -> Result<Vec<u8>, String> {
        self.log.write(SHELL, &format!("Downloading Crate {}", update.version));
        update.download(|_, _| {}, || {}).await.map_err(|error| downloading(&update.version, &error))
    }
}

pub fn check_from_menu(app: &AppHandle) {
    let (Some(versions), Some(main)) = (app.try_state::<Arc<NewVersions>>(), app.try_state::<Arc<MainWindow>>()) else {
        return;
    };
    if !main.on_review_page() {
        versions.log.write(SHELL, "Crate is still starting, so it didn't check for a new version");
        return;
    }
    let (versions, main, app) = (Arc::clone(&versions), Arc::clone(&main), app.clone());
    async_runtime::spawn(async move {
        let news = versions.check(&app).await;
        if let Some(script) = tell_page(&news) {
            main.tell_page(&script);
        }
    });
}

pub fn configured(plugins: &PluginConfig) -> bool {
    plugins.0.get("updater").and_then(|updater| updater.get("pubkey")).and_then(Value::as_str).is_some_and(|key| !key.trim().is_empty())
}

pub fn newer(current: &Version, offered: &Version) -> bool {
    offered > current
}

fn offers_newer(current: Version, release: RemoteRelease) -> bool {
    newer(&current, &release.version)
}

enum Trouble {
    Unreachable,
    Missing,
    Unreadable,
    Unsigned,
    Other,
}

fn trouble(error: &UpdaterError) -> Trouble {
    match error {
        UpdaterError::Reqwest(error) if error.is_decode() => Trouble::Unreadable,
        UpdaterError::Reqwest(_) => Trouble::Unreachable,
        UpdaterError::ReleaseNotFound | UpdaterError::Network(_) => Trouble::Missing,
        UpdaterError::Minisign(_)
        | UpdaterError::Base64(_)
        | UpdaterError::SignatureUtf8(_)
        | UpdaterError::SignedVersionMismatch { .. }
        | UpdaterError::MissingSignedVersion => Trouble::Unsigned,
        UpdaterError::Serialization(_)
        | UpdaterError::Semver(_)
        | UpdaterError::UrlParse(_)
        | UpdaterError::TargetNotFound(_)
        | UpdaterError::TargetsNotFound(_) => Trouble::Unreadable,
        _ => Trouble::Other,
    }
}

pub fn downloading(version: &str, error: &UpdaterError) -> String {
    let couldnt = |reason: &str| format!("Couldn't download Crate {version}: {reason}");
    match trouble(error) {
        Trouble::Unsigned => format!("Crate {version} wasn't signed with Crate's release key, so Crate didn't install it. {BY_HAND}"),
        Trouble::Unreachable => couldnt(UNREACHABLE),
        Trouble::Missing => couldnt("GitHub didn't send the file. Try again later."),
        Trouble::Unreadable => couldnt("the download didn't finish. Try again later."),
        Trouble::Other => couldnt(&error.to_string()),
    }
}

pub fn checking(error: &UpdaterError) -> String {
    let reason = match trouble(error) {
        Trouble::Unreachable => UNREACHABLE.to_owned(),
        Trouble::Missing => "GitHub didn't send the newest version's details. Try again later.".to_owned(),
        Trouble::Unreadable => "Crate couldn't read GitHub's answer. Try again later.".to_owned(),
        Trouble::Unsigned | Trouble::Other => error.to_string(),
    };
    format!("Couldn't check for a new version: {reason}")
}

pub fn installable(exe: &Path) -> Result<&Path, &'static str> {
    let bundle = exe
        .parent()
        .filter(|folder| folder.ends_with("Contents/MacOS"))
        .and_then(Path::parent)
        .and_then(Path::parent)
        .filter(|bundle| bundle.extension().is_some_and(|extension| extension == "app"))
        .ok_or(NOT_AN_APP)?;
    if bundle.components().any(|part| part == Component::Normal(OsStr::new("AppTranslocation"))) {
        return Err(TRANSLOCATED);
    }
    if bundle.starts_with("/Volumes") {
        return Err(ELSEWHERE);
    }
    Ok(bundle)
}

fn app_bundle(exe: io::Result<PathBuf>) -> Result<PathBuf, String> {
    let exe = exe.map_err(|error| format!("Couldn't find Crate.app: {error}"))?;
    installable(&exe).map(Path::to_path_buf).map_err(str::to_owned)
}

pub fn blocked(exe: io::Result<PathBuf>) -> Option<String> {
    app_bundle(exe).err()
}

pub fn reopening(bundle: &Path) -> [&OsStr; 2] {
    [OsStr::new("-n"), bundle.as_os_str()]
}

fn relaunch(bundle: &Path) -> io::Result<()> {
    let status = Command::new(OPEN).args(reopening(bundle)).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).status()?;
    if status.success() { Ok(()) } else { Err(io::Error::other(format!("open ended with {status}"))) }
}

pub fn tell_page(news: &News) -> Option<String> {
    serde_json::to_string(news).ok().map(|json| format!("if (window.crate?.newVersion) {{ window.crate.newVersion({json}); }}"))
}

pub fn report(news: &News) -> String {
    match news {
        News::Off => "Crate was built without a new-version key".to_owned(),
        News::Unchecked => "Crate hasn't checked for a new version".to_owned(),
        News::Latest { version } => format!("Crate {version} is the newest version"),
        News::Available { version, .. } => format!("Crate {version} is available"),
        News::Failed { problem } => problem.clone(),
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;
    use std::path::PathBuf;

    use serde_json::json;

    use super::*;
    use crate::applog;

    fn version(text: &str) -> Version {
        Version::parse(text).expect("version")
    }

    #[test]
    fn offers_only_a_version_newer_than_the_one_running() {
        let cases = [
            ("1.18.0", "1.19.0", true),
            ("1.18.0", "1.18.1", true),
            ("1.18.0", "2.0.0", true),
            ("1.18.0", "1.18.0", false),
            ("1.18.0", "1.17.9", false),
            ("1.18.0", "0.9.0", false),
            ("1.9.0", "1.10.0", true),
            ("1.18.0", "1.18.0-rc.1", false),
        ];
        for (current, offered, expected) in cases {
            assert_eq!(newer(&version(current), &version(offered)), expected, "{current} -> {offered}");
        }
    }

    #[test]
    fn says_plainly_why_it_couldnt_check() {
        let cases = [
            (
                UpdaterError::ReleaseNotFound,
                "Couldn't check for a new version: GitHub didn't send the newest version's details. Try again later.",
            ),
            (
                UpdaterError::Serialization(serde_json::from_str::<Value>("<html>").expect_err("not JSON")),
                "Couldn't check for a new version: Crate couldn't read GitHub's answer. Try again later.",
            ),
            (
                UpdaterError::Semver(Version::parse("soon").expect_err("not a version")),
                "Couldn't check for a new version: Crate couldn't read GitHub's answer. Try again later.",
            ),
            (
                UpdaterError::TargetsNotFound(vec!["darwin-aarch64-app".to_owned()]),
                "Couldn't check for a new version: Crate couldn't read GitHub's answer. Try again later.",
            ),
            (UpdaterError::EmptyEndpoints, "Couldn't check for a new version: Updater does not have any endpoints set."),
        ];
        for (error, text) in cases {
            assert_eq!(checking(&error), text, "{error:?}");
        }
    }

    #[test]
    fn says_plainly_why_it_couldnt_download() {
        let unsigned =
            "Crate 1.19.0 wasn't signed with Crate's release key, so Crate didn't install it. Try again later, or install the DMG by hand.";
        let cases = [
            (
                UpdaterError::Network("Download request failed with status: 404 Not Found".to_owned()),
                "Couldn't download Crate 1.19.0: GitHub didn't send the file. Try again later.",
            ),
            (UpdaterError::SignedVersionMismatch { signed: "1.18.0".to_owned(), announced: "1.19.0".to_owned() }, unsigned),
            (UpdaterError::MissingSignedVersion, unsigned),
            (UpdaterError::SignatureUtf8("????".to_owned()), unsigned),
            (UpdaterError::Io(io::Error::other("disk full")), "Couldn't download Crate 1.19.0: disk full"),
        ];
        for (error, text) in cases {
            assert_eq!(downloading("1.19.0", &error), text, "{error:?}");
        }
    }

    #[test]
    fn is_on_only_when_built_with_a_public_key() {
        let cases = [
            (json!({}), false),
            (json!({"updater": {"endpoints": ["https://example.com/latest.json"]}}), false),
            (json!({"updater": {"pubkey": ""}}), false),
            (json!({"updater": {"pubkey": "  \n"}}), false),
            (json!({"updater": {"pubkey": 1}}), false),
            (json!({"updater": {"pubkey": "dW50cnVzdGVkIGNvbW1lbnQ6"}}), true),
        ];
        for (plugins, expected) in cases {
            let config = PluginConfig(serde_json::from_value::<HashMap<String, Value>>(plugins.clone()).expect("plugins"));
            assert_eq!(configured(&config), expected, "{plugins}");
        }
    }

    #[test]
    fn installs_only_over_a_crate_app_that_is_not_on_a_disk_image_or_translocated() {
        let cases = [
            ("/Applications/Crate.app/Contents/MacOS/crate-desktop", Ok("/Applications/Crate.app")),
            ("/Users/dj/Applications/Crate.app/Contents/MacOS/crate-desktop", Ok("/Users/dj/Applications/Crate.app")),
            ("/Volumes/Crate/Crate.app/Contents/MacOS/crate-desktop", Err(ELSEWHERE)),
            ("/Volumes/Music/Applications/Crate.app/Contents/MacOS/crate-desktop", Err(ELSEWHERE)),
            ("/private/var/folders/xy/T/AppTranslocation/0A1B/d/Crate.app/Contents/MacOS/crate-desktop", Err(TRANSLOCATED)),
            ("/Users/dj/crate/desktop/src-tauri/target/debug/crate-desktop", Err(NOT_AN_APP)),
            ("/Applications/Crate/Contents/MacOS/crate-desktop", Err(NOT_AN_APP)),
            ("crate-desktop", Err(NOT_AN_APP)),
        ];
        for (exe, expected) in cases {
            assert_eq!(installable(Path::new(exe)), expected.map(Path::new), "{exe}");
        }
    }

    #[test]
    fn says_up_front_when_it_cant_install_from_where_it_runs() {
        let cases = [
            (Ok("/Applications/Crate.app/Contents/MacOS/crate-desktop"), None),
            (Ok("/Volumes/Crate/Crate.app/Contents/MacOS/crate-desktop"), Some(ELSEWHERE.to_owned())),
            (Ok("/private/var/folders/xy/T/AppTranslocation/0A1B/d/Crate.app/Contents/MacOS/crate-desktop"), Some(TRANSLOCATED.to_owned())),
            (Ok("/Users/dj/crate/desktop/src-tauri/target/debug/crate-desktop"), Some(NOT_AN_APP.to_owned())),
            (Err("gone"), Some("Couldn't find Crate.app: gone".to_owned())),
        ];
        for (exe, expected) in cases {
            assert_eq!(blocked(exe.map(PathBuf::from).map_err(io::Error::other)), expected, "{exe:?}");
        }
    }

    #[test]
    fn opens_the_new_version_as_a_new_instance_in_front() {
        let bundle = PathBuf::from("/Applications/Crate.app");
        assert_eq!(reopening(&bundle), [OsStr::new("-n"), OsStr::new("/Applications/Crate.app")]);
    }

    #[test]
    fn tells_the_review_page_what_it_found() {
        let cases = [
            (News::Off, r#"{"state":"off"}"#),
            (News::Unchecked, r#"{"state":"unchecked"}"#),
            (News::Latest { version: "1.18.0".to_owned() }, r#"{"state":"latest","version":"1.18.0"}"#),
            (
                News::Available { version: "1.19.0".to_owned(), notes: None, blocked: None },
                r#"{"state":"available","version":"1.19.0","notes":null,"blocked":null}"#,
            ),
            (
                News::Available { version: "1.19.0".to_owned(), notes: None, blocked: Some("Move Crate".to_owned()) },
                r#"{"state":"available","version":"1.19.0","notes":null,"blocked":"Move Crate"}"#,
            ),
            (News::Failed { problem: "Couldn't check".to_owned() }, r#"{"state":"failed","problem":"Couldn't check"}"#),
        ];
        for (news, json) in cases {
            assert_eq!(
                tell_page(&news).as_deref(),
                Some(format!("if (window.crate?.newVersion) {{ window.crate.newVersion({json}); }}").as_str()),
                "{news:?}"
            );
        }
    }

    struct Fake {
        offer: [&'static str; 3],
        from: &'static str,
    }

    impl Offered for Fake {
        fn offer(&self) -> [&str; 3] {
            self.offer
        }
    }

    #[test]
    fn keeps_the_newest_offer_and_reuses_a_download_only_for_the_same_file_and_signature() {
        const GOOD: [&str; 3] = ["1.19.0", "https://example.com/v1.19.0/Crate.app.tar.gz", "sig-a"];
        let cases = [
            (None, ["1.19.0", "https://example.com/v1.19.0/Crate.app.tar.gz", "sig-a"], false),
            (Some(GOOD), GOOD, true),
            (Some(GOOD), ["1.19.0", "https://example.com/fixed/Crate.app.tar.gz", "sig-a"], false),
            (Some(GOOD), ["1.19.0", "https://example.com/v1.19.0/Crate.app.tar.gz", "sig-b"], false),
            (Some(GOOD), ["1.20.0", "https://example.com/v1.20.0/Crate.app.tar.gz", "sig-c"], false),
        ];
        for (kept, offer, reused) in cases {
            let kept = kept.map(|offer| Found { update: Fake { offer, from: "earlier check" }, archive: Some(vec![1, 2, 3]) });
            let found = refound(kept, Fake { offer, from: "this check" });
            assert_eq!((found.update.from, found.update.offer), ("this check", offer), "{offer:?}");
            assert_eq!(found.archive.is_some(), reused, "{offer:?}");
        }
    }

    #[test]
    fn keeps_why_an_install_failed_for_the_review_page_that_loads_next() {
        let folder = tempfile::tempdir().expect("temporary folder");
        let versions = NewVersions::new(true, Arc::new(AppLog::new(folder.path().join("app.log"), applog::ROTATE_AFTER)));
        let problem = versions.fail("Couldn't install Crate 1.19.0: cancelled".to_owned());
        assert_eq!(versions.news(), News::Failed { problem: problem.clone() });
        assert_eq!(problem, "Couldn't install Crate 1.19.0: cancelled");
    }

    #[test]
    fn logs_what_it_found() {
        let cases = [
            (News::Off, "Crate was built without a new-version key"),
            (News::Unchecked, "Crate hasn't checked for a new version"),
            (News::Latest { version: "1.18.0".to_owned() }, "Crate 1.18.0 is the newest version"),
            (News::Available { version: "1.19.0".to_owned(), notes: Some("Fixes".to_owned()), blocked: None }, "Crate 1.19.0 is available"),
            (News::Failed { problem: "Couldn't check for a new version: offline".to_owned() }, "Couldn't check for a new version: offline"),
        ];
        for (news, line) in cases {
            assert_eq!(report(&news), line, "{news:?}");
        }
    }
}
