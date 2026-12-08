#[path = "../../src/runtime/ps5/fs.rs"]
mod native_fs;
use std::{fs, path::PathBuf};
fn main() {
    let base=PathBuf::from(std::env::args_os().nth(1).expect("fresh scratch directory"));
    let tree=base.join("owned");let outside=base.join("outside");
    fs::create_dir(&outside).unwrap();fs::write(outside.join("keep"),b"preserve").unwrap();
    fs::create_dir(&tree).unwrap();fs::create_dir(tree.join("nested")).unwrap();
    fs::write(tree.join("nested/stats"),b"old").unwrap();
    std::os::unix::fs::symlink(&outside,tree.join("external-link")).unwrap();
    native_fs::remove_dir_all(&tree).unwrap();assert!(!tree.exists());
    assert_eq!(fs::read(outside.join("keep")).unwrap(),b"preserve");
    fs::create_dir(&tree).unwrap();
    let path=tree.join("stats");
    let file=fs::OpenOptions::new().create_new(true).write(true).open(&path).unwrap();drop(file);
    assert_eq!(native_fs::remove_dir_all(&path).unwrap_err().kind(),std::io::ErrorKind::NotADirectory);
    assert!(path.exists());
    assert_eq!(native_fs::remove_dir_all(&base.join("missing")).unwrap_err().kind(),std::io::ErrorKind::NotFound);
    assert_eq!(native_fs::remove_dir_all(std::path::Path::new("relative")).unwrap_err().kind(),std::io::ErrorKind::InvalidInput);
    native_fs::remove_dir_all(&tree).unwrap();
    println!("native filesystem: PASS (nested removal, recreate/create_new, symlink isolation, errors)");
}
