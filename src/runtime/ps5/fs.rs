// Native BigApp filesystem operations use full paths. Rust's fd-relative tree
// removal may use syscalls unavailable to a title; never report an uncleared
// package as empty. Symlinks are unlinked, not traversed.
use std::{fs, io, path::Path};

pub fn remove_dir_all(path: &Path) -> io::Result<()> {
    if !path.is_absolute() { return Err(io::Error::new(io::ErrorKind::InvalidInput, "native removal needs an absolute path")); }
    // Native lstat is denied even for title-owned files. Directory entries expose
    // their no-follow type without that syscall. Reject roots and unknown entries.
    let parent = path.parent().ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "cannot remove a filesystem root"))?;
    let name = path.file_name().ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "missing directory name"))?;
    let mut kind = None;
    for entry in fs::read_dir(parent)? {
        let entry = entry?;
        if entry.file_name() == name { kind = Some(entry.file_type()?); break; }
    }
    let kind = kind.ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "directory entry not found"))?;
    if kind.is_symlink() { return fs::remove_file(path); }
    if !kind.is_dir() { return Err(io::Error::new(io::ErrorKind::NotADirectory, "not a directory")); }
    for entry in fs::read_dir(path)? {
        let entry = entry?;
        if entry.file_type()?.is_dir() { remove_dir_all(&entry.path())?; }
        else { fs::remove_file(entry.path())?; }
    }
    fs::remove_dir(path)
}
