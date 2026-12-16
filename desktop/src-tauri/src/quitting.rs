use std::sync::Mutex;

use crate::lock;

pub const QUIT_ITEM: &str = "quit";
pub const ASK_PAGE: &str = "if (window.crateSort) { window.crateSort.quit(); } else { window.__TAURI__.core.invoke('quit'); }";

#[derive(Debug, PartialEq, Eq)]
pub enum Quit {
    Now,
    AskPage,
}

#[derive(Default)]
pub struct Guard(Mutex<Option<String>>);

impl Guard {
    pub fn set(&self, reason: Option<String>) -> Option<String> {
        let mut held = lock(&self.0);
        if *held == reason {
            return None;
        }
        held.clone_from(&reason);
        Some(reason.map_or_else(
            || "Quitting no longer asks the review page first".to_owned(),
            |why| format!("Quitting asks the review page first, for {why}"),
        ))
    }

    pub fn step(&self, on_boot_page: bool) -> Quit {
        if lock(&self.0).is_some() && !on_boot_page { Quit::AskPage } else { Quit::Now }
    }
}

pub fn is_quit(text: &str) -> bool {
    text.starts_with("Quit")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn quits_at_once_unless_the_review_page_has_something_to_lose() {
        let guard = Guard::default();
        assert_eq!(guard.step(false), Quit::Now);
        guard.set(Some("unsaved changes".to_owned()));
        assert_eq!(guard.step(false), Quit::AskPage);
        assert_eq!(guard.step(true), Quit::Now);
        guard.set(None);
        assert_eq!(guard.step(false), Quit::Now);
    }

    #[test]
    fn says_what_changed_only_when_the_reason_changes() {
        let guard = Guard::default();
        assert_eq!(guard.set(None), None);
        assert_eq!(
            guard.set(Some("unsaved changes".to_owned())).as_deref(),
            Some("Quitting asks the review page first, for unsaved changes")
        );
        assert_eq!(guard.set(Some("unsaved changes".to_owned())), None);
        assert_eq!(guard.set(None).as_deref(), Some("Quitting no longer asks the review page first"));
    }

    #[test]
    fn finds_the_quit_item_by_its_text() {
        let cases = [("Quit Crate Sort", true), ("Quit", true), ("Hide Crate Sort", false), ("Close Window", false)];
        for (text, expected) in cases {
            assert_eq!(is_quit(text), expected, "{text}");
        }
    }
}
