// Split screen with more than four clients, so that bots (docs/mods.md, Bots) fill a map
// beside the players, as CoD Xe has it (src/game/iw4/mp_tu6/components/patches.cpp).
//
// A split screen game's server stock has four clients: three instructions load 4 where a
// game of another kind uses sv_maxclients, and split screen leaves sv_maxclients at 4.
// The build makes those instructions load 18 (xtask/src/patch_generated.rs), room for as
// many clients as any game has; this sets sv_maxclients as SV_SpawnServer starts, before
// CL_AllocatePerLocalClientMemory caches it, when the splitscreen dvar is on.
//
// MW2_SPLITSCREEN_CLIENTS: the clients a split screen server has, 4 (as stock) to 18 (the
// default).

use crate::env;
use crate::guest::{GuestFunction, Memory, PPCContext, Register, guest_hook, preserving};
use crate::log::{log_info, log_warn};
use crate::runtime::kernel;
use crate::title::{T_Dvar_GetBool, T_Dvar_SetIntByName, T_SV_SpawnServer};
use std::sync::LazyLock;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

const STOCK: u32 = 4;
const MOST: u32 = 18;

static CLIENTS: LazyLock<u32> = LazyLock::new(|| {
    let asked = env::number(c"MW2_SPLITSCREEN_CLIENTS", MOST.into());
    if (u64::from(STOCK)..=u64::from(MOST)).contains(&asked) {
        asked as u32
    } else {
        log_warn!("split screen: MW2_SPLITSCREEN_CLIENTS is 4 to 18, not %llu", asked);
        MOST
    }
});

// "splitscreen" and "sv_maxclients", in guest memory: made once.
fn names(memory: Memory) -> (u32, u32) {
    static AT: AtomicU32 = AtomicU32::new(0);
    let mut at = AT.load(Relaxed);
    if at == 0 {
        at = kernel::allocate_guest(32, 16);
        memory.store_bytes(at, b"splitscreen\0");
        memory.store_bytes(at + 16, b"sv_maxclients\0");
        AT.store(at, Relaxed);
    }
    (at, at + 16)
}

// Calls `function` with these arguments, from a frame of its own; every register put back.
fn call(ctx: &mut PPCContext, memory: Memory, function: GuestFunction, arguments: &[u32]) -> u32 {
    preserving(ctx, |ctx| {
        ctx.r1.u64 = u64::from(ctx.r1.as_u32().wrapping_sub(0x100) & !0xF);
        for (index, &argument) in arguments.iter().enumerate() {
            match index {
                0 => ctx.r3.u64 = argument.into(),
                1 => ctx.r4.u64 = argument.into(),
                _ => unreachable!("two arguments at most"),
            }
        }
        function.call(ctx, memory);
        ctx.r3.as_u32()
    })
}

// SV_SpawnServer(server, mapIsPreloaded, savegame, cheats)
guest_hook!(T_SV_SpawnServer, |ctx, memory| {
    let clients = *CLIENTS;
    if clients != STOCK {
        let (split, max) = names(memory);
        if call(ctx, memory, T_Dvar_GetBool, &[split]) & 0xFF != 0 {
            call(ctx, memory, T_Dvar_SetIntByName, &[max, clients]);
            log_info!("split screen: the server has %u clients", clients);
        }
    }
    T_SV_SpawnServer.original(ctx, memory);
});
