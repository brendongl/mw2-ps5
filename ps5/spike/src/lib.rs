#[path = "../../../src/runtime/ps5/net.rs"]
mod native_socket;
#[path = "../../../src/runtime/ps5/fs.rs"]
mod native_fs;
// Native-title ABI probe. Success requires the on-console report, not just linking.
use std::sync::{Arc, Mutex, Condvar};
use std::time::{Duration, Instant};
unsafe extern "C" { fn mw2_ps5_log(message: *const std::ffi::c_char); }
fn log(s: &str) { let s=std::ffi::CString::new(s).unwrap(); unsafe { mw2_ps5_log(s.as_ptr()); } }
thread_local! { static VALUE: std::cell::Cell<u32> = const { std::cell::Cell::new(7) }; }
#[unsafe(no_mangle)]
pub extern "C" fn mw2_rust_probe() -> i32 {
    std::panic::set_hook(Box::new(|info| log(&format!("PROBE PANIC: {info}"))));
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
    let unique=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
    let tree=std::path::PathBuf::from(format!("/data/mw2-ps5/probe/cleanup-{unique}"));
    std::fs::create_dir(&tree).unwrap();std::fs::create_dir(tree.join("nested")).unwrap();
    std::fs::write(tree.join("nested/owned"),b"old stats").unwrap();
    let result=std::fs::remove_dir_all(&tree);
    log(&format!("std remove_dir_all: {result:?}; root remains={}",tree.exists()));
    log(&format!("root lstat={:?}",std::fs::symlink_metadata(&tree)));
    log(&format!("root read_dir={:?}",std::fs::read_dir(&tree).map(|it|it.map(|e| e.map(|x|(x.file_name(),x.file_type()))).collect::<Vec<_>>())));
    log(&format!("nested lstat={:?}",std::fs::symlink_metadata(tree.join("nested"))));
    log(&format!("unlink owned={:?}",std::fs::remove_file(tree.join("nested/owned"))));
    log(&format!("rmdir nested={:?}",std::fs::remove_dir(tree.join("nested"))));
    log(&format!("rmdir root={:?}",std::fs::remove_dir(&tree)));
    if tree.exists() { native_fs::remove_dir_all(&tree).unwrap(); }
    assert!(!tree.exists());
    std::fs::create_dir(&tree).unwrap();std::fs::create_dir(tree.join("nested")).unwrap();
    std::fs::write(tree.join("nested/owned"),b"old stats").unwrap();
    native_fs::remove_dir_all(&tree).unwrap();assert!(!tree.exists());
    std::fs::create_dir(&tree).unwrap();
    let mut file=std::fs::OpenOptions::new().write(true).create_new(true).open(tree.join("owned")).unwrap();
    use std::io::Write;file.write_all(b"new stats").unwrap();drop(file);
    assert_eq!(std::fs::read(tree.join("owned")).unwrap(),b"new stats");
    native_fs::remove_dir_all(&tree).unwrap();
    log("Native full-path tree removal + recreate/create_new + readback PASS");
    use std::os::fd::AsRawFd;
    let socket=std::net::UdpSocket::bind(std::net::SocketAddrV4::new(std::net::Ipv4Addr::LOCALHOST,0)).unwrap();
    // A watchdog bounds this probe even if a platform ignores MSG_DONTWAIT.
    std::thread::spawn(|| { std::thread::sleep(Duration::from_secs(5)); log("FAIL: UDP probe timed out"); std::process::exit(3); });
    let mut bytes=[0u8;16];
    let recv=|bytes: &mut [u8]| unsafe { libc::recvfrom(socket.as_raw_fd(),bytes.as_mut_ptr().cast(),bytes.len(),libc::MSG_DONTWAIT,std::ptr::null_mut(),std::ptr::null_mut()) };
    let rc=recv(&mut bytes);let error=std::io::Error::last_os_error();
    log(&format!("UDP MSG_DONTWAIT empty receive rc={rc} error={error}"));
    assert_eq!(rc,-1);assert_eq!(error.kind(),std::io::ErrorKind::WouldBlock);
    socket.send_to(b"mw2",socket.local_addr().unwrap()).unwrap();
    let until=Instant::now()+Duration::from_secs(1);
    loop { let n=recv(&mut bytes);if n>=0 {assert_eq!(&bytes[..n as usize],b"mw2");break;}
        assert_eq!(std::io::Error::last_os_error().kind(),std::io::ErrorKind::WouldBlock);
        assert!(Instant::now()<until);std::thread::sleep(Duration::from_millis(1));
    }
    log("UDP MSG_DONTWAIT + loopback PASS");
    native_socket::set_nonblocking(&socket,true).unwrap();
    assert_eq!(socket.recv_from(&mut bytes).unwrap_err().kind(),std::io::ErrorKind::WouldBlock);
    socket.send_to(b"native",socket.local_addr().unwrap()).unwrap();
    let until=Instant::now()+Duration::from_secs(1);
    let (n,from)=loop {match socket.recv_from(&mut bytes) {
        Ok(packet)=>break packet,
        Err(e) if e.kind()==std::io::ErrorKind::WouldBlock && Instant::now()<until=>std::thread::sleep(Duration::from_millis(1)),
        Err(e)=>panic!("native loopback receive: {e}"),
    }};
    assert_eq!(&bytes[..n],b"native");assert_eq!(from,socket.local_addr().unwrap());
    native_socket::set_nonblocking(&socket,false).unwrap();
    socket.send_to(b"blocking",socket.local_addr().unwrap()).unwrap();
    let(n,_)=socket.recv_from(&mut bytes).unwrap();assert_eq!(&bytes[..n],b"blocking");
    log("UDP native SO_NBIO + empty receive + packet/source + blocking restore PASS");

    0
}
#[unsafe(no_mangle)] pub extern "C" fn mw2_stat_size() -> usize { std::mem::size_of::<libc::stat>() }
#[unsafe(no_mangle)] pub extern "C" fn mw2_dirent_size() -> usize { std::mem::size_of::<libc::dirent>() }
