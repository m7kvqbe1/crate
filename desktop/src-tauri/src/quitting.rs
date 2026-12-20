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

#[derive(Clone, Debug, Default, PartialEq, Eq)]
enum Heard {
    #[default]
    Nothing,
    Clear,
    Losing(String),
}

impl Heard {
    fn reason(&self) -> Option<&str> {
        match self {
            Self::Losing(why) => Some(why),
            Self::Nothing | Self::Clear => None,
        }
    }
}

#[derive(Default)]
pub struct Guard(Mutex<Heard>);

impl Guard {
    pub fn set(&self, reason: Option<String>) -> Option<String> {
        self.hear(reason.map_or(Heard::Clear, Heard::Losing))
    }

    pub fn forget(&self) -> Option<String> {
        self.hear(Heard::Nothing)
    }

    fn hear(&self, heard: Heard) -> Option<String> {
        let mut held = lock(&self.0);
        let changed = held.reason() != heard.reason();
        let line = changed.then(|| {
            heard.reason().map_or_else(
                || "Quitting no longer asks the review page first".to_owned(),
                |why| format!("Quitting asks the review page first, for {why}"),
            )
        });
        *held = heard;
        line
    }

    pub fn step(&self, on_boot_page: bool) -> Quit {
        if lock(&self.0).reason().is_some() && !on_boot_page { Quit::AskPage } else { Quit::Now }
    }

    pub fn may_restart(&self, on_boot_page: bool) -> Result<(), String> {
        restart(&lock(&self.0), on_boot_page)
    }
}

fn restart(heard: &Heard, on_boot_page: bool) -> Result<(), String> {
    match (on_boot_page, heard) {
        (true, _) => Err("Crate is still starting. Try again once your library is open.".to_owned()),
        (false, Heard::Nothing) => {
            Err("Crate couldn't tell whether anything is in progress, so it won't restart yet. Try again in a moment.".to_owned())
        }
        (false, Heard::Losing(why)) => Err(format!("Crate won't restart for the new version yet, because of {why}.")),
        (false, Heard::Clear) => Ok(()),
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
    fn restarts_only_once_the_review_page_has_said_nothing_would_be_lost() {
        let cases = [
            (Heard::Clear, false, Ok(())),
            (Heard::Clear, true, Err("Crate is still starting. Try again once your library is open.")),
            (
                Heard::Nothing,
                false,
                Err("Crate couldn't tell whether anything is in progress, so it won't restart yet. Try again in a moment."),
            ),
            (
                Heard::Losing("unsaved changes and a mix being made".to_owned()),
                false,
                Err("Crate won't restart for the new version yet, because of unsaved changes and a mix being made."),
            ),
            (Heard::Losing("a stick being written".to_owned()), true, Err("Crate is still starting. Try again once your library is open.")),
        ];
        for (heard, on_boot_page, expected) in cases {
            assert_eq!(restart(&heard, on_boot_page), expected.map_err(str::to_owned), "{heard:?} {on_boot_page}");
        }
    }

    #[test]
    fn forgets_what_the_review_page_said_when_it_loads_again() {
        let guard = Guard::default();
        assert!(guard.may_restart(false).is_err());
        guard.set(None);
        assert_eq!(guard.may_restart(false), Ok(()));
        guard.set(Some("a library update".to_owned()));
        assert!(guard.may_restart(false).is_err());
        assert_eq!(guard.forget().as_deref(), Some("Quitting no longer asks the review page first"));
        assert_eq!(guard.step(false), Quit::Now);
        assert!(guard.may_restart(false).is_err());
        assert_eq!(guard.forget(), None);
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
        let cases = [("Quit Crate", true), ("Quit", true), ("Hide Crate", false), ("Close Window", false)];
        for (text, expected) in cases {
            assert_eq!(is_quit(text), expected, "{text}");
        }
    }
}
