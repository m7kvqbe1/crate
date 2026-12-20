const COMMANDS: &[&str] = &["retry", "open_log", "quit", "guard", "zoom", "new_version", "new_version_check", "new_version_install"];

fn main() {
    let manifest = tauri_build::AppManifest::new().commands(COMMANDS);
    if let Err(error) = tauri_build::try_build(tauri_build::Attributes::new().app_manifest(manifest)) {
        eprintln!("tauri-build failed: {error:#}");
        std::process::exit(1);
    }
}
