// Instructions of the title changed in its recompiled code: what CoD Xe writes over the
// running executable's instructions, which a recompiled image cannot take at run time.
//
// Split screen gives its server four clients (CL_AllocatePerLocalClientMemory,
// SV_AllocateClientMemory and SV_Startup each load 4 where a game of another kind reads
// sv_maxclients), so bots (docs/mods.md, Bots) fill no more than four seats beside the
// players. CoD Xe (src/game/iw4/mp_tu6/components/patches.cpp, SetSplitscreenClientLimits)
// makes each 18, the most a game of any kind has, and sets sv_maxclients to 18 as a split
// screen server starts (src/hooks/split_screen_clients.rs here).
//
// Each change names the function the instruction is in, the instruction as XenonRecomp's
// comment gives it, and the statement it is recompiled to, which must be the only such
// pair in that function; anything else stops the build. A changed statement is marked, so a
// tree kept from an earlier build (--keep-generated) is changed once.

use crate::Result;
use std::fs;
use std::path::Path;

struct Change {
    function: &'static str,
    comment: &'static str,
    statement: &'static str,
    to: &'static str,
}

const MARK: &str = " // ps5: split screen clients (xtask/src/patch_generated.rs)";

// TU6 multiplayer.
const SPLIT_SCREEN_CLIENTS: [Change; 3] = [
    // 0x82188B50 CL_AllocatePerLocalClientMemory: each view's client-state history.
    Change { function: "82188A58", comment: "// li r28,4", statement: "r28.s64 = 4;", to: "r28.s64 = 18;" },
    // 0x822BF8E8 SV_AllocateClientMemory: the server hunk's room for clients.
    Change { function: "822BF890", comment: "// li r11,4", statement: "r11.s64 = 4;", to: "r11.s64 = 18;" },
    // 0x822BF734 SV_Startup: the clients the server allocates.
    Change { function: "822BF6B0", comment: "// li r8,4", statement: "ctx.r8.s64 = 4;", to: "ctx.r8.s64 = 18;" },
];

/// The changes, into the recompiled tree `rust` of the TU6 multiplayer.
pub fn split_screen_clients(rust: &Path) -> Result {
    let chunks = rust.join("chunks");
    let mut files = Vec::new();
    for entry in fs::read_dir(&chunks).map_err(|e| format!("{}: {e}", chunks.display()))? {
        let path = entry.map_err(|e| e.to_string())?.path().join("src/lib.rs");
        if path.is_file() {
            files.push(path);
        }
    }
    files.sort();
    for change in &SPLIT_SCREEN_CLIENTS {
        let head = format!("pub unsafe extern \"C\" fn __imp__sub_{}(", change.function);
        let mut found = None;
        for path in &files {
            let text = fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
            if let Some(start) = text.find(&head) {
                found = Some((path.clone(), text, start));
                break;
            }
        }
        let (path, text, start) = found.ok_or(format!("no recompiled sub_{}", change.function))?;
        let end = text[start + head.len()..]
            .find("\npub unsafe extern \"C\" fn ")
            .map_or(text.len(), |at| start + head.len() + at);
        let body = &text[start..end];
        let lines: Vec<&str> = body.split('\n').collect();
        let mut at = Vec::new();
        for (k, line) in lines.iter().enumerate() {
            if line.trim() == change.comment {
                at.push(k);
            }
        }
        let [k] = at[..] else {
            return Err(format!(
                "sub_{}: {} instructions `{}`, one expected",
                change.function,
                at.len(),
                change.comment
            ));
        };
        let next = lines.get(k + 1).copied().unwrap_or_default();
        if next.trim() == format!("{}{MARK}", change.to) {
            continue;
        }
        if next.trim() != change.statement {
            return Err(format!(
                "sub_{}: `{}` is recompiled to `{}`, not `{}`",
                change.function,
                change.comment,
                next.trim(),
                change.statement
            ));
        }
        let indent = &next[..next.len() - next.trim_start().len()];
        let mut changed: Vec<String> = lines.iter().map(|line| line.to_string()).collect();
        changed[k + 1] = format!("{indent}{}{MARK}", change.to);
        let text = format!("{}{}{}", &text[..start], changed.join("\n"), &text[end..]);
        fs::write(&path, text).map_err(|e| format!("{}: {e}", path.display()))?;
        println!("    sub_{}: {} -> {}", change.function, change.statement, change.to);
    }
    Ok(())
}
