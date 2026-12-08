//! C owns the SDK's siginfo/ucontext layout; Rust only sees the fault address.
use super::*;
use std::ffi::c_void;
unsafe extern "C" {
    fn mw2_ps5_install_faults(handler: unsafe extern "C" fn(*const c_void) -> i32) -> i32;
}
unsafe extern "C" fn recover(address: *const c_void) -> i32 {
    i32::from(watch_handle_fault(address.cast()))
}
pub fn install() {
    if unsafe { mw2_ps5_install_faults(recover) } != 0 {
        platform::print_line(c"PS5 fault-handler installation failed");
        platform::exit_now(1);
    }
}
pub fn register_thread(name: &CStr) {
    keep_name(name);
    name_for_the_system(name);
}
pub fn unregister_thread() {
    NAME.set(ptr::null());
}
#[unsafe(no_mangle)]
extern "C" fn MW2ReportBadIndirectCall(address: u32) -> ! {
    fault_line!("[E] PS5: no recompiled function for indirect call {:08X}\n", address);
    platform::exit_now(1)
}
