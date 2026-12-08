//! Native BigApp socket options. FreeBSD FIONBIO/F_SETFL are denied on PS5.
//! SO_NBIO follows the public 360-rcomp PS5 backend; verified by our native probe.
#![allow(unsafe_code)] // Audited native FFI boundary, shared with the console ABI probe.
use std::io;
use std::os::fd::AsRawFd;

pub fn set_nonblocking(socket: &impl AsRawFd, enabled: bool) -> io::Result<()> {
    const SO_NBIO: libc::c_int = 0x1200;
    let value = libc::c_int::from(enabled);
    let rc = unsafe {
        libc::setsockopt(socket.as_raw_fd(), libc::SOL_SOCKET, SO_NBIO,
            (&value as *const libc::c_int).cast(), std::mem::size_of_val(&value) as libc::socklen_t)
    };
    if rc == 0 { Ok(()) } else { Err(io::Error::last_os_error()) }
}
