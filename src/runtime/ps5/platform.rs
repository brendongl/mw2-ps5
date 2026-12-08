//! Native PS5 host boundary. No Linux syscall numbers or pthread layouts.
use super::*;
use std::sync::atomic::{AtomicUsize, Ordering};
static MAIN: AtomicUsize = AtomicUsize::new(0);
unsafe extern "C" {
    fn mw2_ps5_defaults();
    fn mw2_ps5_stderr() -> *mut c_void;
    fn mw2_ps5_thread_id() -> u32;
    fn mw2_ps5_protect(address: *mut c_void, bytes: usize, write: c_int) -> c_int;
    fn mw2_ps5_memory(usable: *mut u64, free: *mut u64);
    fn pthread_setname_np(thread: libc::pthread_t, name: *const c_char) -> c_int;
    fn backtrace(frames: *mut *mut c_void, size: c_int) -> c_int;
    fn backtrace_symbols_fd(frames: *const *mut c_void, size: c_int, fd: c_int);
}
pub fn initialise() {
    MAIN.store(unsafe { libc::pthread_self() } as usize, Ordering::Relaxed);
}
pub fn standard_error() -> *mut c_void {
    unsafe { mw2_ps5_stderr() }
}
pub fn default_thread_stack() -> usize {
    8 << 20
}
pub fn thread_id() -> u32 {
    unsafe { mw2_ps5_thread_id() }
}
pub fn is_main_thread() -> bool {
    unsafe { libc::pthread_self() as usize == MAIN.load(Ordering::Relaxed) }
}
pub fn set_thread_name(name: &CStr) {
    unsafe {
        pthread_setname_np(libc::pthread_self(), name.as_ptr());
    }
}
// Keep native default priorities until hardware profiling demonstrates a need.
pub fn lower_thread_priority() {}
pub fn idle_thread_priority() {}
pub fn print_backtrace(why: &CStr) {
    print_line(why);
    let mut frames = [std::ptr::null_mut(); 64];
    unsafe {
        let n = backtrace(frames.as_mut_ptr(), 64);
        backtrace_symbols_fd(frames.as_ptr(), n, 2);
    }
}
pub fn processor_threads() -> u32 {
    unsafe { libc::sysconf(libc::_SC_NPROCESSORS_ONLN).max(1) as u32 }
}
pub fn thread_clock() -> usize {
    0
} // No portable handle for another thread's CPU clock.
pub fn thread_time(_clock: usize) -> Option<u64> {
    None
}
#[cfg(feature = "diagnostics")]
pub fn thread_cpu_time() -> u64 {
    let mut time: libc::timespec = unsafe { std::mem::zeroed() };
    if unsafe { libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut time) } != 0 {
        static WARN: std::sync::Once = std::sync::Once::new();
        WARN.call_once(|| crate::log::log_warn!("PS5 diagnostic thread CPU clock unavailable; CPU-time fields are unknown"));
        return 0;
    }
    (time.tv_sec as u64).saturating_mul(1_000_000_000).saturating_add(time.tv_nsec as u64)
}
pub fn processor_load(_load: &mut Load) -> bool {
    false
} // Unknown, not a fabricated measurement.
pub fn memory_state(memory: &mut MemoryState) {
    unsafe { mw2_ps5_memory(&mut memory.usable, &mut memory.free) }
}
pub fn open_library(_path: &CStr) -> *mut c_void {
    std::ptr::null_mut()
}
pub fn loaded_library(_path: &CStr) -> *mut c_void {
    std::ptr::null_mut()
}
pub unsafe fn symbol(_library: *mut c_void, _name: &CStr) -> *mut c_void {
    std::ptr::null_mut()
}
pub fn machine_id() -> Vec<u8> {
    // Persistent installation identity; avoids depending on Linux /etc/machine-id.
    const PATH: &str = "/data/mw2-ps5/machine-id";
    if let Ok(id) = std::fs::read(PATH) {
        if id.len() == 16 {
            return id;
        }
    }
    let mut id = [0u8; 16];
    unsafe { libc::arc4random_buf(id.as_mut_ptr().cast(), id.len()) };
    if std::fs::write(PATH, id).is_err() {
        return Vec::new();
    }
    id.to_vec()
}
pub fn local_hour_minute() -> (u32, u32) {
    unsafe {
        let now = libc::time(std::ptr::null_mut());
        let mut tm = std::mem::zeroed();
        if libc::localtime_r(&now, &mut tm).is_null() { (0, 0) } else { (tm.tm_hour as u32, tm.tm_min as u32) }
    }
}
pub fn random() -> u64 {
    let mut v = 0u64;
    unsafe { libc::arc4random_buf((&raw mut v).cast(), 8) };
    v
}
pub unsafe fn protect(address: *mut u8, len: usize, writable: bool) -> bool {
    unsafe { mw2_ps5_protect(address.cast(), len, i32::from(writable)) == 0 }
}

pub fn apply_defaults() {
    unsafe {
        mw2_ps5_defaults();
    }
}
