//! Actual MW2 watch code at the PS5's 16 KiB granularity, on real host VM aliases.
#![allow(dead_code)]
use std::ffi::c_void;
unsafe extern "C" {fn test_arena()->*mut u8;fn test_shadow()->*mut u8;fn test_signals(cb:extern "C" fn(*const c_void)->i32);fn test_protect(p:*mut u8,n:usize,w:i32)->i32;}
mod runtime {
    pub mod bridge {pub struct WatchCosts {pub faults:u64,pub protects:u64,pub protect_nanoseconds:u64}}
    pub mod report {pub fn on()->bool {true}}
    pub mod guest_memory {
        use std::sync::atomic::{AtomicPtr,Ordering};
        pub static BASE:AtomicPtr<u8>=AtomicPtr::new(std::ptr::null_mut());
        pub const PHYSICAL_BASE:u32=0xa0000000;pub const PHYSICAL_END:u32=0xc0000000;
        pub fn base()->*mut u8 {BASE.load(Ordering::Relaxed)}
    }
    pub mod platform {
        pub unsafe fn protect(p:*mut u8,n:usize,w:bool)->bool {unsafe {crate::test_protect(p,n,i32::from(w))==0}}
    }
}
#[path="../../src/runtime/gpu/memory_watch.rs"] mod watch;
extern "C" fn recover(p:*const c_void)->i32 {i32::from(watch::handle_fault(p))}
fn main() {
    assert_eq!(watch::PAGE_BYTES,16384);
    let base=unsafe {test_arena()};let shadow=unsafe {test_shadow()};
    runtime::guest_memory::BASE.store(base,std::sync::atomic::Ordering::Relaxed);
    unsafe {test_signals(recover)};
    watch::set_shadow(shadow,0x20000000);
    assert!(watch::enabled());
    let a=base.wrapping_add(0xa0000000);let b=base.wrapping_add(0xc0000000);
    unsafe {a.write_volatile(11);assert_eq!(b.read_volatile(),11);}
    assert!(watch::serve(0,16384,1,0,1));
    assert_eq!(unsafe {shadow.read_volatile()},11);
    let stamp=watch::track(0,16384,0,1);assert_ne!(stamp,0);assert!(watch::unwritten(0,16384,stamp));
    // Write in a different 4 KiB quarter through the second physical aperture.
    unsafe {b.add(4096).write_volatile(22)};
    assert_eq!(unsafe {a.add(4096).read_volatile()},22);
    assert!(!watch::unwritten(0,1,stamp));
    assert!(!watch::serve(0,16384,2,0,2)); // submission 1 still owns the old shadow
    assert_eq!(unsafe {shadow.add(4096).read_volatile()},0);
    assert!(watch::serve(0,16384,2,1,10));
    assert_eq!(unsafe {shadow.add(4096).read_volatile()},22);
    // Fault at either alias invalidates the same 16 KiB page.
    unsafe {a.add(8192).write_volatile(33)};
    assert!(watch::serve(0,16384,3,2,20));
    assert_eq!(unsafe {shadow.add(8192).read_volatile()},33);
    // Boundary-spanning writes loosen both pages before a bulk host write.
    assert!(watch::serve(16384,16384,4,3,30));
    watch::will_write(0xa0003fff,2);
    unsafe {a.add(16383).write_volatile(44);a.add(16384).write_volatile(55)};
    assert!(watch::serve(0,32768,5,4,40));
    assert_eq!(unsafe {shadow.add(16383).read_volatile()},44);
    assert_eq!(unsafe {shadow.add(16384).read_volatile()},55);
    assert!(!watch::handle_fault(base.cast()));
    assert!(!watch::serve(0x1fffffff,2,6,5,41));
    assert!(!watch::serve(0,0,6,5,41));
    watch::set_shadow(std::ptr::null_mut(),0);
    assert!(!watch::enabled());
    unsafe {a.write_volatile(66);b.add(16384).write_volatile(77)}; // all protections restored
    assert_eq!(unsafe {b.read_volatile()},66);
    println!("PASS: actual write-watch,16KiB pages,aliased writes,shadow coherency,in-flight protection,shutdown ({} recovered faults)",watch::costs().faults);
}
