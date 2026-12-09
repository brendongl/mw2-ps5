// MW2_UNLOCK_ALL=1 (the PS5's default): every player plays at rank 70 with every
// challenge done -- every weapon, attachment, camo, perk, killstreak, title and emblem
// -- and Create a Class open from the first match. This port is for jumping into a match
// with friends, not for earning ranks.
//
// The title keeps a stats buffer for each controller, laid out by mp/playerdata.def
// (launcher/src/playerdata_layout.rs, the launcher's UNLOCK EVERYTHING and RANK use the
// same): three slots each, 8196 bytes apart, 25136 bytes a controller, from 0x830D7DF4
// (LiveStorage_SetStat's getter, sub_8227C078), each buffer 4 bytes into its slot. A slot is changed only when it opens with
// the layout's version and checksum, so an empty one or another layout is left alone.
// The buffers are looked at a few times a second, from the controller reads: a player who
// signs in, or whose stats load later, is unlocked as soon as they are there. What the
// title saves of them afterwards stays unlocked.

#[path = "../../launcher/src/playerdata_layout.rs"]
#[allow(dead_code)]
mod layout;

use crate::env;
use crate::guest::Memory;
use crate::log::log_info;
use crate::runtime::guest_memory;
use std::sync::LazyLock;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

const STATS: u32 = 0x830D_7DF4;
const CONTROLLER: u32 = 25136;
const SLOT: u32 = 8196;
const SLOTS: u32 = 3;
// A slot's buffer starts 4 bytes in, as the offline file's does (found on the host: the
// first controller's offline stats at 0x830D9DFC, slot 1).
const LEAD: u32 = 4;
const CONTROLLERS: u32 = 4;

static ON: LazyLock<bool> = LazyLock::new(|| env::flag(c"MW2_UNLOCK_ALL"));
static READS: AtomicU32 = AtomicU32::new(0);
static DONE: AtomicU32 = AtomicU32::new(0); // a bit per slot, once logged

fn le32(memory: Memory, address: u32) -> u32 {
    u32::from_le_bytes(memory.u32_at(address).to_be_bytes())
}

fn put_le32(memory: Memory, address: u32, value: u32) {
    memory.store_u32(address, u32::from_be_bytes(value.to_le_bytes()));
}

fn set_bit(memory: Memory, array: u32, index: u16) {
    let at = array + u32::from(index / 8);
    memory.store_u8(at, memory.u8_at(at) | 1 << (index % 8));
}

fn unlocked(memory: Memory, at: u32) -> bool {
    let last = &layout::CHALLENGES[layout::CHALLENGES.len() - 1];
    le32(memory, at + layout::EXPERIENCE) >= layout::MAX_EXPERIENCE
        && memory.u8_at(at + layout::CHALLENGE_STATE + u32::from(last.index)) > last.tiers
        && memory.u8_at(at + layout::KILLSTREAK_UNLOCKED) != 0
}

fn unlock(memory: Memory, at: u32) {
    put_le32(memory, at + layout::EXPERIENCE, layout::MAX_EXPERIENCE);
    for challenge in &layout::CHALLENGES {
        let index = u32::from(challenge.index);
        memory.store_u8(at + layout::CHALLENGE_STATE + index, challenge.tiers + 1);
        put_le32(memory, at + layout::CHALLENGE_PROGRESS + 4 * index, challenge.target);
    }
    for &index in &layout::TITLES {
        set_bit(memory, at + layout::TITLE_UNLOCKED, index);
    }
    for &index in &layout::ICONS {
        set_bit(memory, at + layout::ICON_UNLOCKED, index);
    }
    for &index in &layout::KILLSTREAKS {
        set_bit(memory, at + layout::KILLSTREAK_UNLOCKED, index);
    }
}

/// At every controller read; looks at the buffers every 32nd.
pub fn tick() {
    if !*ON || READS.fetch_add(1, Relaxed) % 32 != 0 {
        return;
    }
    let memory = guest_memory::memory();
    for controller in 0..CONTROLLERS {
        for slot in 0..SLOTS {
            let at = STATS + controller * CONTROLLER + slot * SLOT + LEAD;
            if le32(memory, at) != layout::VERSION || le32(memory, at + 4) != layout::FORMAT || unlocked(memory, at) {
                continue;
            }
            unlock(memory, at);
            let bit = 1 << (controller * SLOTS + slot);
            if DONE.fetch_or(bit, Relaxed) & bit == 0 {
                log_info!("unlocks: controller %u's stats (slot %u) at rank 70, everything unlocked", controller, slot);
            }
        }
    }
}
