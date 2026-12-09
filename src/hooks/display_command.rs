// Cbuf_AddText(localClientNum, text): what the menus and the title's own code queue for
// the console. The PS5 Display screen's choices queue `ps5_display <setting> <value>`,
// which runtime/display.rs saves and the console never sees. MW2_TRACE_CBUF (diagnostic
// builds) shows the commands a menu runs, so a flow the player clicks through can be
// typed instead.

use crate::guest::{Register, guest_hook};
use crate::runtime::display;
use crate::title::T_Cbuf_AddText;

// The longest line looked at; the Display screen's are far shorter.
const LONGEST: usize = 256;

guest_hook!(T_Cbuf_AddText, |ctx, memory| {
    let address = ctx.r4.as_u32();
    let mut line = Vec::new();
    if address != 0 {
        for at in 0..LONGEST as u32 {
            let byte = memory.u8_at(address.wrapping_add(at));
            if byte == 0 {
                break;
            }
            line.push(byte);
        }
    }
    #[cfg(feature = "diagnostics")]
    if crate::env::flag(c"MW2_TRACE_CBUF") {
        crate::log::log_info!("cbuf(%u): %s", ctx.r3.as_u32(), crate::log::c_string(line.clone()).as_c_str());
    }
    let first = line.split(|&byte| byte == b'\n' || byte == b';').next().unwrap_or_default();
    if display::command(first.trim_ascii()) {
        return;
    }
    T_Cbuf_AddText.original(ctx, memory);
});
