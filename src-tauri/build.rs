fn main() {
    // Embed the branded ICO directly into the Windows application executable.
    // Do not rely only on the bundle icon list: Explorer/taskbar reads the PE
    // executable resource before the Tauri window has a chance to set WM_SETICON.
    println!("cargo:rerun-if-changed=icons/icon.ico");
    let windows = tauri_build::WindowsAttributes::new()
        .window_icon_path("icons/icon.ico");
    let attributes = tauri_build::Attributes::new().windows_attributes(windows);
    tauri_build::try_build(attributes).expect("Tauri build/resource generation failed");

    // Windows' default executable stack is too small for this Tauri app's
    // generated command/context code. Set an explicit 8 MiB reserve for all
    // application binaries in both debug and release profiles.
    if std::env::var("CARGO_CFG_TARGET_OS").is_ok_and(|target| target == "windows") {
        println!("cargo:rustc-link-arg-bins=/STACK:8388608");
    }
}
