use std::ffi::OsStr;
use std::io;
use std::path::Path;
use std::process::{Command, Stdio};
use std::thread;

const OPEN: &str = "/usr/bin/open";

pub fn open(target: &OsStr) -> io::Result<()> {
    run(&[target])
}

pub fn reveal(path: &Path) -> io::Result<()> {
    run(&[OsStr::new("-R"), path.as_os_str()])
}

fn run(arguments: &[&OsStr]) -> io::Result<()> {
    let mut opening = Command::new(OPEN).args(arguments).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).spawn()?;
    thread::Builder::new().name("open".to_owned()).spawn(move || opening.wait())?;
    Ok(())
}
