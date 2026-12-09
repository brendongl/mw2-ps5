// The PS5's Display screen (Options > DISPLAY, mapport/examples/ps5_menus.rs): the size the
// console sends to the screen, the size the game draws at, and antialiasing. A choice is
// saved at once, to display.txt beside the settings file, and takes effect the next time
// the game starts: the renderer's sizes are fixed when it starts.
//
// The menu's choices run `ps5_display <setting> <value>` (hooks/display_command.rs), and
// the screen shows ui_ps5_output, ui_ps5_render and ui_ps5_aa, which the start sets from
// the file (hooks/mods.rs). A setting in the .env file wins over the screen's.
//
//   output  2160 | 1440 | 1080            MW2_PS5_OUTPUT 3840x2160, 2560x1440, 1920x1080
//   render  2160 | 1836 | 1620 | 1440 | 1080   MW2_RENDER x MW2_SCALE (below)
//   aa      auto | on | off               auto: off when drawing above 1440p
//
// The default is 4K drawn at 4K, without antialiasing: on four-player split screen each
// player gets a whole 1080p view, and antialiasing at 4K costs the heavy maps 4 fps.

// What only the PS5 starts with (apply, report) is unused elsewhere.
#![cfg_attr(not(target_vendor = "sie"), allow(dead_code))]

use crate::env;
use crate::log::{log_info, log_warn};
use std::ffi::CString;
use std::path::PathBuf;

/// A render choice: its height, the title's frame, and the scale it is drawn at.
const RENDERS: [(u32, &str, u32); 5] =
    [(2160, "1280x720", 3), (1836, "1088x612", 3), (1620, "960x540", 3), (1440, "1280x720", 2), (1080, "960x540", 2)];
const OUTPUTS: [(u32, &str); 3] = [(2160, "3840x2160"), (1440, "2560x1440"), (1080, "1920x1080")];
const AAS: [&str; 3] = ["auto", "on", "off"];

#[derive(Clone, PartialEq)]
pub struct Choices {
    pub output: u32,
    pub render: u32,
    pub aa: &'static str,
}

impl Default for Choices {
    fn default() -> Self {
        Choices { output: 2160, render: 2160, aa: "auto" }
    }
}

fn path() -> PathBuf {
    if cfg!(target_vendor = "sie") { PathBuf::from("/data/mw2-ps5/display.txt") } else { PathBuf::from("display.txt") }
}

impl Choices {
    fn set(&mut self, key: &str, value: &str) -> bool {
        match key {
            "output" => match value.parse().ok().filter(|v| OUTPUTS.iter().any(|o| o.0 == *v)) {
                Some(v) => self.output = v,
                None => return false,
            },
            "render" => match value.parse().ok().filter(|v| RENDERS.iter().any(|r| r.0 == *v)) {
                Some(v) => self.render = v,
                None => return false,
            },
            "aa" => match AAS.iter().find(|a| **a == value) {
                Some(a) => self.aa = a,
                None => return false,
            },
            _ => return false,
        }
        true
    }

    pub fn load() -> Choices {
        let mut choices = Choices::default();
        let text = std::fs::read_to_string(path()).unwrap_or_default();
        for line in text.lines() {
            if let Some((key, value)) = line.split_once('=') {
                choices.set(key.trim(), value.trim());
            }
        }
        choices
    }

    fn save(&self) {
        let text = format!("output={}\nrender={}\naa={}\n", self.output, self.render, self.aa);
        if std::fs::write(path(), text).is_err() {
            log_warn!("display: cannot write %s", crate::log::c_string(path().to_string_lossy().as_bytes()).as_c_str());
        }
    }

    /// Antialiasing, decided: auto is off above 1440p.
    fn antialiasing(&self) -> bool {
        match self.aa {
            "on" => true,
            "off" => false,
            _ => self.render <= 1440,
        }
    }
}

/// The switches the choices make, under any the .env file set. Before the renderer starts.
pub fn apply() {
    let choices = Choices::load();
    let output = OUTPUTS.iter().find(|o| o.0 == choices.output).map_or("3840x2160", |o| o.1);
    let (_, frame, scale) = RENDERS.iter().find(|r| r.0 == choices.render).copied().unwrap_or(RENDERS[0]);
    // MW2_RENDER and MW2_SCALE go together: one the .env file set keeps its partner.
    if !env::is_set(c"MW2_RENDER") && !env::is_set(c"MW2_SCALE") {
        env::set(c"MW2_RENDER", &CString::new(frame).unwrap());
        env::set(c"MW2_SCALE", &CString::new(scale.to_string()).unwrap());
    }
    env::set(c"MW2_PS5_OUTPUT", &CString::new(output).unwrap());
    if !choices.antialiasing() && !env::is_set(c"MW2_MSAA") {
        env::set(c"MW2_NO_MSAA", c"1");
    }
}

/// What apply decided, once the log is open.
pub fn report() {
    log_info!(
        "display: screen %s, drawn %sx%s, antialiasing %s (Options > Display)",
        env::text(c"MW2_PS5_OUTPUT").unwrap_or(c"?"),
        env::text(c"MW2_RENDER").unwrap_or(c"?"),
        env::text(c"MW2_SCALE").unwrap_or(c"?"),
        if env::flag(c"MW2_NO_MSAA") { c"off" } else { c"on" }
    );
}

/// The settings the Display screen shows, as console lines for the start.
pub fn menu_lines() -> Vec<CString> {
    let choices = Choices::load();
    [("ui_ps5_output", choices.output.to_string()), ("ui_ps5_render", choices.render.to_string()), ("ui_ps5_aa", choices.aa.to_string())]
        .into_iter()
        .map(|(dvar, value)| CString::new(format!("set {dvar} {value}")).unwrap())
        .collect()
}

/// A line the menus queue for the console: true when it was the Display screen's
/// `ps5_display <setting> <value>`, which is saved here and goes no further.
pub fn command(line: &[u8]) -> bool {
    let Some(rest) = line.strip_prefix(b"ps5_display ") else { return false };
    let text = String::from_utf8_lossy(rest);
    let mut words = text.split_whitespace();
    let (Some(key), Some(value)) = (words.next(), words.next()) else { return true };
    let mut choices = Choices::load();
    let before = choices.clone();
    if !choices.set(key, value) {
        log_warn!("display: no setting %s %s", crate::log::c_string(key.as_bytes()).as_c_str(), crate::log::c_string(value.as_bytes()).as_c_str());
    } else if choices != before {
        choices.save();
        log_info!(
            "display: %s set to %s, for the next start",
            crate::log::c_string(key.as_bytes()).as_c_str(),
            crate::log::c_string(value.as_bytes()).as_c_str()
        );
    }
    true
}
