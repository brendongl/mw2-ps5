//! The 32-bit guest window is reserved VA, backed only where used.
use super::*;
unsafe extern "C" {
    fn mw2_ps5_reserve() -> *mut u8;
    fn mw2_ps5_map_physical(base: *mut u8) -> i32;
    fn mw2_ps5_commit(address: *mut u8, size: usize) -> i32;
}
pub fn reserve_space() -> bool {
    let p = unsafe { mw2_ps5_reserve() };
    mw2_guest_base.store(p, Ordering::Relaxed);
    !p.is_null()
}
pub fn map_physical_aperture() -> bool {
    unsafe { mw2_ps5_map_physical(base()) == 0 }
}
pub fn commit(address: u32, size: u32) -> bool {
    if u64::from(address) + u64::from(size) > SPACE {
        return false;
    }
    unsafe { mw2_ps5_commit(base().wrapping_add(address as usize), size as usize) == 0 }
}
