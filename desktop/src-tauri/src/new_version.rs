use std::sync::{Arc, Mutex};

use semver::Version;
use serde::Serialize;
use serde_json::Value;
use tauri::async_runtime;
use tauri::utils::config::PluginConfig;
use tauri::{AppHandle, Manager};
use tauri_plugin_updater::{Error as UpdaterError, RemoteRelease, UpdaterExt};

use crate::applog::AppLog;
use crate::lock;
use crate::window::MainWindow;

pub const MENU_ITEM: &str = "new-version";
pub const MENU_TEXT: &str = "Check for New Version…";
const SHELL: &str = "shell";
const UNREACHABLE: &str = "Crate couldn't reach GitHub. Check the Mac is online, then try again.";

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(tag = "state", rename_all = "camelCase")]
pub enum News {
    Off,
    Unchecked,
    Latest { version: String },
    Available { version: String, notes: Option<String> },
    Failed { problem: String },
}

pub struct NewVersions {
    configured: bool,
    log: Arc<AppLog>,
    news: Mutex<News>,
}

impl NewVersions {
    pub fn new(configured: bool, log: Arc<AppLog>) -> Self {
        let news = if configured { News::Unchecked } else { News::Off };
        Self { configured, log, news: Mutex::new(news) }
    }

    pub fn news(&self) -> News {
        lock(&self.news).clone()
    }

    pub async fn check(&self, app: &AppHandle) -> News {
        if !self.configured {
            return News::Off;
        }
        let news = self.look(app).await.unwrap_or_else(|problem| News::Failed { problem });
        self.log.write(SHELL, &report(&news));
        if !matches!(news, News::Failed { .. }) {
            *lock(&self.news) = news.clone();
        }
        news
    }

    async fn look(&self, app: &AppHandle) -> Result<News, String> {
        self.log.write(SHELL, "Checking for a new version");
        let offered = app
            .updater_builder()
            .version_comparator(offers_newer)
            .build()
            .map_err(|error| checking(&error))?
            .check()
            .await
            .map_err(|error| checking(&error))?;
        Ok(offered.map_or_else(
            || News::Latest { version: app.package_info().version.to_string() },
            |update| News::Available { version: update.version, notes: update.body },
        ))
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
    Other,
}

fn trouble(error: &UpdaterError) -> Trouble {
    match error {
        UpdaterError::Reqwest(error) if error.is_decode() => Trouble::Unreadable,
        UpdaterError::Reqwest(_) => Trouble::Unreachable,
        UpdaterError::ReleaseNotFound => Trouble::Missing,
        UpdaterError::Serialization(_)
        | UpdaterError::Semver(_)
        | UpdaterError::UrlParse(_)
        | UpdaterError::TargetNotFound(_)
        | UpdaterError::TargetsNotFound(_) => Trouble::Unreadable,
        _ => Trouble::Other,
    }
}

pub fn checking(error: &UpdaterError) -> String {
    let reason = match trouble(error) {
        Trouble::Unreachable => UNREACHABLE.to_owned(),
        Trouble::Missing => "GitHub didn't send the newest version's details. Try again later.".to_owned(),
        Trouble::Unreadable => "Crate couldn't read GitHub's answer. Try again later.".to_owned(),
        Trouble::Other => error.to_string(),
    };
    format!("Couldn't check for a new version: {reason}")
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

    use serde_json::json;

    use super::*;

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
    fn tells_the_review_page_what_it_found() {
        let cases = [
            (News::Off, r#"{"state":"off"}"#),
            (News::Unchecked, r#"{"state":"unchecked"}"#),
            (News::Latest { version: "1.18.0".to_owned() }, r#"{"state":"latest","version":"1.18.0"}"#),
            (News::Available { version: "1.19.0".to_owned(), notes: None }, r#"{"state":"available","version":"1.19.0","notes":null}"#),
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

    #[test]
    fn logs_what_it_found() {
        let cases = [
            (News::Off, "Crate was built without a new-version key"),
            (News::Unchecked, "Crate hasn't checked for a new version"),
            (News::Latest { version: "1.18.0".to_owned() }, "Crate 1.18.0 is the newest version"),
            (News::Available { version: "1.19.0".to_owned(), notes: Some("Fixes".to_owned()) }, "Crate 1.19.0 is available"),
            (News::Failed { problem: "Couldn't check for a new version: offline".to_owned() }, "Couldn't check for a new version: offline"),
        ];
        for (news, line) in cases {
            assert_eq!(report(&news), line, "{news:?}");
        }
    }
}
