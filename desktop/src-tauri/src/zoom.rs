use tauri::{LogicalPosition, LogicalRect, LogicalSize};

pub const LEVELS: [f64; 5] = [1.0, 1.25, 1.5, 1.75, 2.0];
const SMALLEST: LogicalSize<f64> = LogicalSize { width: 960.0, height: 500.0 };

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Step {
    In,
    Out,
    Reset,
}

pub struct Item {
    pub id: &'static str,
    pub text: &'static str,
    pub accelerator: &'static str,
    step: Step,
}

pub const ITEMS: [Item; 3] = [
    Item { id: "zoom-in", text: "Zoom In", accelerator: "CmdOrCtrl+=", step: Step::In },
    Item { id: "zoom-out", text: "Zoom Out", accelerator: "CmdOrCtrl+-", step: Step::Out },
    Item { id: "actual-size", text: "Actual Size", accelerator: "CmdOrCtrl+0", step: Step::Reset },
];

pub struct Geometry {
    pub inner: LogicalSize<f64>,
    pub outer: LogicalSize<f64>,
    pub area: Option<LogicalRect<f64, f64>>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Growth {
    pub size: LogicalSize<f64>,
    pub position: LogicalPosition<f64>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Plan {
    pub level: f64,
    pub growth: Option<Growth>,
}

pub fn step(id: &str) -> Option<Step> {
    ITEMS.iter().find(|item| item.id == id).map(|item| item.step)
}

pub fn ask_page(step: Step) -> &'static str {
    match step {
        Step::In => "if (window.crate?.zoom) { window.crate.zoom('in'); }",
        Step::Out => "if (window.crate?.zoom) { window.crate.zoom('out'); }",
        Step::Reset => "if (window.crate?.zoom) { window.crate.zoom('reset'); }",
    }
}

pub fn plan(asked: f64, shown: f64, window: &Geometry) -> Result<Plan, String> {
    if !LEVELS.contains(&asked) {
        return Err(format!("Crate Dig can't zoom to {asked}"));
    }
    let fitted = LEVELS.into_iter().rev().filter(|level| *level <= asked).find_map(|level| fit(level, shown, window));
    Ok(fitted.unwrap_or(Plan { level: LEVELS[0], growth: None }))
}

pub fn min_size(level: f64, configured: LogicalSize<f64>) -> LogicalSize<f64> {
    let needed = needs(level);
    LogicalSize::new(configured.width.max(needed.width), configured.height.max(needed.height))
}

pub fn report(asked: f64, plan: &Plan) -> String {
    let grown =
        plan.growth.map_or_else(String::new, |growth| format!(" and grew the window to {}x{}", growth.size.width, growth.size.height));
    let capped = if plan.level < asked { format!(", as the screen has no room for {}%", asked * 100.0) } else { String::new() };
    format!("Zoomed to {}%{grown}{capped}", plan.level * 100.0)
}

fn needs(level: f64) -> LogicalSize<f64> {
    LogicalSize::new(SMALLEST.width * level, SMALLEST.height * level)
}

fn holds(room: LogicalSize<f64>, needed: LogicalSize<f64>) -> bool {
    room.width >= needed.width && room.height >= needed.height
}

fn fit(level: f64, shown: f64, window: &Geometry) -> Option<Plan> {
    let needed = needs(level);
    if holds(window.inner, needed) {
        return Some(Plan { level, growth: None });
    }
    let area = window.area?;
    let frame = LogicalSize::new(window.outer.width - window.inner.width, window.outer.height - window.inner.height);
    let room = LogicalSize::new(area.size.width - frame.width, area.size.height - frame.height);
    holds(room, needed).then(|| {
        let ratio = level / shown;
        let size = LogicalSize::new(
            side(window.inner.width, ratio, needed.width, room.width),
            side(window.inner.height, ratio, needed.height, room.height),
        );
        let position = centred(area, LogicalSize::new(size.width + frame.width, size.height + frame.height));
        Plan { level, growth: Some(Growth { size, position }) }
    })
}

fn side(now: f64, ratio: f64, least: f64, most: f64) -> f64 {
    (now * ratio).round().max(least).min(most)
}

fn centred(area: LogicalRect<f64, f64>, outer: LogicalSize<f64>) -> LogicalPosition<f64> {
    let offset = |free: f64| (free / 2.0).floor().max(0.0);
    LogicalPosition::new(area.position.x + offset(area.size.width - outer.width), area.position.y + offset(area.size.height - outer.height))
}

#[cfg(test)]
mod tests {
    use muda::accelerator::{Accelerator, CMD_OR_CTRL, Code};

    use super::*;

    const LAPTOP: LogicalRect<f64, f64> =
        LogicalRect { position: LogicalPosition { x: 0.0, y: 39.0 }, size: LogicalSize { width: 1800.0, height: 1130.0 } };
    const MONITOR: LogicalRect<f64, f64> =
        LogicalRect { position: LogicalPosition { x: 1800.0, y: 25.0 }, size: LogicalSize { width: 2560.0, height: 1415.0 } };
    const TITLE_BAR: f64 = 28.0;

    fn window(width: f64, height: f64, area: Option<LogicalRect<f64, f64>>) -> Geometry {
        Geometry { inner: LogicalSize::new(width, height), outer: LogicalSize::new(width, height + TITLE_BAR), area }
    }

    fn full_screen() -> Geometry {
        Geometry { inner: LogicalSize::new(1800.0, 1169.0), outer: LogicalSize::new(1800.0, 1169.0), area: Some(LAPTOP) }
    }

    fn stays(level: f64) -> Result<Plan, String> {
        Ok(Plan { level, growth: None })
    }

    fn grows(level: f64, (width, height): (f64, f64), (x, y): (f64, f64)) -> Result<Plan, String> {
        Ok(Plan { level, growth: Some(Growth { size: LogicalSize::new(width, height), position: LogicalPosition::new(x, y) }) })
    }

    #[test]
    fn finds_the_step_for_each_zoom_item() {
        let cases = [("zoom-in", Some(Step::In)), ("zoom-out", Some(Step::Out)), ("actual-size", Some(Step::Reset)), ("quit", None)];
        for (id, expected) in cases {
            assert_eq!(step(id), expected, "{id}");
        }
    }

    #[test]
    fn asks_the_review_page_to_zoom_so_it_can_remember_the_level() {
        let cases = [
            (Step::In, "if (window.crate?.zoom) { window.crate.zoom('in'); }"),
            (Step::Out, "if (window.crate?.zoom) { window.crate.zoom('out'); }"),
            (Step::Reset, "if (window.crate?.zoom) { window.crate.zoom('reset'); }"),
        ];
        for (step, script) in cases {
            assert_eq!(ask_page(step), script, "{step:?}");
        }
    }

    #[test]
    fn binds_keys_the_menu_can_read() {
        let keys: Vec<_> = ITEMS.iter().map(|item| (item.text, item.accelerator.parse::<Accelerator>())).collect();
        assert_eq!(
            keys,
            [
                ("Zoom In", Ok(Accelerator::new(CMD_OR_CTRL, Code::Equal))),
                ("Zoom Out", Ok(Accelerator::new(CMD_OR_CTRL, Code::Minus))),
                ("Actual Size", Ok(Accelerator::new(CMD_OR_CTRL, Code::Digit0))),
            ]
        );
    }

    #[test]
    fn grows_a_window_too_small_for_the_zoom_as_much_as_the_page_grows() {
        let opened = window(1280.0, 820.0, Some(LAPTOP));
        let cases = [
            ("125% fits the window Crate Dig opens with", 1.25, 1.0, &opened, stays(1.25)),
            ("125% to 150% grows the window by 1.2", 1.5, 1.25, &opened, grows(1.5, (1536.0, 984.0), (132.0, 98.0))),
            (
                "150% to 175% grows the window up to the screen",
                1.75,
                1.5,
                &window(1536.0, 984.0, Some(LAPTOP)),
                grows(1.75, (1792.0, 1102.0), (4.0, 39.0)),
            ),
            ("a saved 150% grows a new window to fill the screen", 1.5, 1.0, &opened, grows(1.5, (1800.0, 1102.0), (0.0, 39.0))),
            ("the laptop has no room for 200%", 2.0, 1.75, &window(1792.0, 1102.0, Some(LAPTOP)), stays(1.75)),
            ("a saved 200% opens at 175% on the laptop", 2.0, 1.0, &opened, grows(1.75, (1800.0, 1102.0), (0.0, 39.0))),
            (
                "a saved 200% fits a bigger monitor",
                2.0,
                1.0,
                &window(1280.0, 820.0, Some(MONITOR)),
                grows(2.0, (2560.0, 1387.0), (1800.0, 25.0)),
            ),
            ("zooming out leaves the window alone", 1.25, 1.75, &window(1792.0, 1102.0, Some(LAPTOP)), stays(1.25)),
            ("a full-screen window never grows", 2.0, 1.0, &full_screen(), stays(1.75)),
            ("without the screen's size the window stays put", 1.5, 1.0, &window(1280.0, 820.0, None), stays(1.25)),
            ("only Crate Dig's levels", 1.1, 1.0, &opened, Err("Crate Dig can't zoom to 1.1".to_owned())),
        ];
        for (case, asked, shown, window, expected) in cases {
            assert_eq!(plan(asked, shown, window), expected, "{case}");
        }
    }

    #[test]
    fn keeps_the_window_big_enough_for_the_zoom() {
        let configured = LogicalSize::new(960.0, 600.0);
        let cases =
            [(1.0, (960.0, 600.0)), (1.25, (1200.0, 625.0)), (1.5, (1440.0, 750.0)), (1.75, (1680.0, 875.0)), (2.0, (1920.0, 1000.0))];
        for (level, (width, height)) in cases {
            assert_eq!(min_size(level, configured), LogicalSize::new(width, height), "{level}");
        }
    }

    #[test]
    fn logs_how_far_it_zoomed_and_how_the_window_grew() {
        let growth = Some(Growth { size: LogicalSize::new(1800.0, 1102.0), position: LogicalPosition::new(0.0, 39.0) });
        let cases = [
            (1.25, Plan { level: 1.25, growth: None }, "Zoomed to 125%"),
            (1.5, Plan { level: 1.5, growth }, "Zoomed to 150% and grew the window to 1800x1102"),
            (2.0, Plan { level: 1.75, growth }, "Zoomed to 175% and grew the window to 1800x1102, as the screen has no room for 200%"),
            (2.0, Plan { level: 1.75, growth: None }, "Zoomed to 175%, as the screen has no room for 200%"),
        ];
        for (asked, plan, expected) in cases {
            assert_eq!(report(asked, &plan), expected, "{asked} {plan:?}");
        }
    }
}
