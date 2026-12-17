use std::sync::Mutex;

use crate::lock;

pub const QUIT_ITEM: &str = "quit";

#[derive(Debug, PartialEq, Eq)]
pub enum Quit {
    Now,
    AskPage,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Asked {
    InCrate,
    #[cfg_attr(not(target_os = "macos"), allow(dead_code))]
    ByMacos,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(usize)]
pub enum Reply {
    Cancel = 0,
    Now = 1,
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

pub fn ask_page(asked: Asked) -> &'static str {
    match asked {
        Asked::InCrate => "if (window.crate) { window.crate.quit(); } else { window.__TAURI__.core.invoke('quit'); }",
        Asked::ByMacos => "if (window.crate) { window.crate.quit({ unprompted: true }); } else { window.__TAURI__.core.invoke('quit'); }",
    }
}

pub fn reply(step: Quit, ask_page: impl FnOnce() -> bool) -> Reply {
    if step == Quit::AskPage && ask_page() { Reply::Cancel } else { Reply::Now }
}

pub fn is_quit(text: &str) -> bool {
    text.starts_with("Quit")
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;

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
    fn cancels_the_quit_only_while_the_review_page_is_asking() {
        let cases = [(Quit::Now, None, Reply::Now), (Quit::AskPage, Some(true), Reply::Cancel), (Quit::AskPage, Some(false), Reply::Now)];
        for (step, asking, expected) in cases {
            let asked = Cell::new(false);
            let answer = reply(step, || {
                asked.set(true);
                asking.unwrap_or(true)
            });
            assert_eq!((answer, asked.get()), (expected, asking.is_some()), "{asking:?}");
        }
    }

    #[test]
    fn tells_the_review_page_when_macos_asked_so_it_can_default_to_cancel() {
        let cases = [
            (Asked::InCrate, "if (window.crate) { window.crate.quit(); } else { window.__TAURI__.core.invoke('quit'); }"),
            (
                Asked::ByMacos,
                "if (window.crate) { window.crate.quit({ unprompted: true }); } else { window.__TAURI__.core.invoke('quit'); }",
            ),
        ];
        for (asked, script) in cases {
            assert_eq!(ask_page(asked), script, "{asked:?}");
        }
    }

    #[test]
    fn answers_macos_with_its_terminate_reply_values() {
        assert_eq!([Reply::Cancel as usize, Reply::Now as usize], [0, 1]);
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
        let cases = [("Quit Crate Dig", true), ("Quit", true), ("Hide Crate Dig", false), ("Close Window", false)];
        for (text, expected) in cases {
            assert_eq!(is_quit(text), expected, "{text}");
        }
    }
}
