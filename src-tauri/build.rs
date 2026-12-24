fn main() {
    tauri_build::build();

    // Windows' default executable stack is too small for this Tauri app's
    // generated command/context code. Set an explicit 8 MiB reserve for all
    // application binaries in both debug and release profiles.
    if std::env::var("CARGO_CFG_TARGET_OS").is_ok_and(|target| target == "windows") {
        println!("cargo:rustc-link-arg-bins=/STACK:8388608");
    }
}
