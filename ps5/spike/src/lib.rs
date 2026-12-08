//! Native-title ABI probe. Success requires the on-console report, not just linking.
use std::sync::{Arc, Mutex, Condvar};
use std::time::{Duration, Instant};
unsafe extern "C" { fn mw2_ps5_log(message: *const std::ffi::c_char); }
fn log(s: &str) { let s=std::ffi::CString::new(s).unwrap(); unsafe { mw2_ps5_log(s.as_ptr()); } }
thread_local! { static VALUE: std::cell::Cell<u32> = const { std::cell::Cell::new(7) }; }
#[unsafe(no_mangle)]
pub extern "C" fn mw2_rust_probe() -> i32 {
    log("MW2 Rust std probe starts");
    let state=Arc::new((Mutex::new(false),Condvar::new()));
    let child=state.clone();
    let start=Instant::now();
    VALUE.with(|v| v.set(42));
    let t=std::thread::Builder::new().name("mw2-probe".into()).stack_size(2<<20).spawn(move || {
        VALUE.with(|v| { assert_eq!(v.get(),7); v.set(99); });
        std::thread::sleep(Duration::from_millis(20));
        let (lock,cv)=&*child; *lock.lock().unwrap()=true; cv.notify_one();
    }).unwrap();
    let (lock,cv)=&*state;
    let (done,timeout)=cv.wait_timeout_while(lock.lock().unwrap(),Duration::from_secs(5),|v| !*v).unwrap();
    assert!(*done && !timeout.timed_out()); drop(done); t.join().unwrap();
    VALUE.with(|v| assert_eq!(v.get(),42));
    assert!(start.elapsed() >= Duration::from_millis(20));
    std::fs::create_dir_all("/data/mw2-ps5/probe").unwrap();
    let path="/data/mw2-ps5/probe/readback";
    std::fs::write(path,b"MW2 native Rust persistent readback\n").unwrap();
    assert_eq!(std::fs::read(path).unwrap(),b"MW2 native Rust persistent readback\n");
    assert_eq!(std::fs::metadata(path).unwrap().len(),36);
    assert!(std::fs::read_dir("/data/mw2-ps5/probe").unwrap().any(|e| e.unwrap().file_name()=="readback"));
    assert_eq!(std::fs::read("/data/mw2-ps5/probe/absent").unwrap_err().kind(),std::io::ErrorKind::NotFound);
    log("MW2 Rust std probe PASS: TLS threads condvar time file metadata dir errno");
    0
}
#[unsafe(no_mangle)] pub extern "C" fn mw2_stat_size() -> usize { std::mem::size_of::<libc::stat>() }
#[unsafe(no_mangle)] pub extern "C" fn mw2_dirent_size() -> usize { std::mem::size_of::<libc::dirent>() }
