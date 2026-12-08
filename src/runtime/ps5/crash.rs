//! C owns the SDK's siginfo/ucontext layout; Rust only sees the fault address.
use super::*;
use std::ffi::c_void;
unsafe extern "C" {
    #[cfg(feature = "diagnostics")]
    fn mw2_ps5_install_sampling() -> i32;
    #[cfg(feature = "diagnostics")]
    fn mw2_ps5_register_sample(name: *const c_char);
    #[cfg(feature = "diagnostics")]
    fn mw2_ps5_unregister_sample();
    #[cfg(feature = "diagnostics")]
    fn mw2_ps5_sample_threads();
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
    #[cfg(feature = "diagnostics")]
    {
        if unsafe { mw2_ps5_install_sampling() } != 0 {
            platform::print_line(c"PS5 diagnostic sample-handler installation failed");
            platform::exit_now(1);
        }
        let seconds = watchdog_seconds();
        if seconds != 0 {
            log_info!("PS5 diagnostic watchdog armed for %u seconds", seconds);
            std::thread::Builder::new().stack_size(platform::default_thread_stack()).spawn(move || {
                std::thread::sleep(std::time::Duration::from_secs(u64::from(seconds)));
                sample_every_thread();
                bridge::on_fault();
                platform::exit_now(5);
            }).expect("native diagnostic watchdog thread");
        }
    }
}
#[cfg(feature = "diagnostics")]
pub fn sample_every_thread() {
    kernel::sync_objects::report_waits();
    crate::hooks::report_predicate_waits();
    unsafe { mw2_ps5_sample_threads() };
}
pub fn register_thread(name: &CStr) {
    #[cfg(feature = "diagnostics")]
    unsafe { mw2_ps5_register_sample(name.as_ptr()) };
    report::thread_started(&report::System,name);
    keep_name(name);
    name_for_the_system(name);
}
pub fn unregister_thread() {
    #[cfg(feature = "diagnostics")]
    unsafe { mw2_ps5_unregister_sample() };
    report::thread_ended(&report::System);
    NAME.set(ptr::null());
}
#[unsafe(no_mangle)]
extern "C" fn MW2ReportBadIndirectCall(address: u32) -> ! {
    fault_line!("[E] PS5: no recompiled function for indirect call {:08X}\n", address);
    platform::exit_now(1)
}
