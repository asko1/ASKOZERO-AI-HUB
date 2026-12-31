#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
const fail = (message) => { throw new Error(`[Windows taskbar icon] ${message}`); };
const tauri = JSON.parse(read('src-tauri/tauri.conf.json'));
const appId = tauri.identifier;
if (appId !== 'com.askozero.aihub') fail(`Unexpected app identifier: ${appId}`);
if (tauri.app?.windows?.find((item) => item.label === 'main')?.visible !== false) fail('Main window must start hidden so Explorer cannot cache a generic icon before native icon assignment.');
const icons = tauri.bundle?.icon ?? [];
for (const required of ['icons/32x32.png', 'icons/128x128.png', 'icons/128x128@2x.png', 'icons/icon.ico']) {
  if (!icons.includes(required)) fail(`Tauri bundle is missing ${required}`);
}
const iconSource = path.join(root, 'src-tauri', 'icons', 'icon.ico');
if (!fs.existsSync(iconSource)) fail('Branded multi-resolution ICO source is missing.');
const resources = tauri.bundle?.resources ?? {};
if (Object.values(resources).some((target) => String(target).replaceAll('\\', '/') === 'icons/ASKOZERO.ico')) fail('A duplicate runtime ICO must not be installed; use the embedded executable icon.');
const installerHooks = tauri.bundle?.windows?.nsis?.installerHooks;
if (installerHooks !== 'nsis/installer-hooks.nsh') fail('The NSIS post-install icon hook is not configured.');
const installerHook = read('src-tauri/nsis/installer-hooks.nsh');
if (!installerHook.includes('NSIS_HOOK_POSTINSTALL') || !installerHook.includes('IfFileExists "$INSTDIR\\${MAINBINARYNAME}.exe"')) fail('The installer must verify the main EXE before writing shortcuts.');
if (!installerHook.includes('CreateShortcut') || !installerHook.includes('SetLnkAppUserModelId')) fail('The installer must set the embedded EXE icon and matching AppUserModelID on created Start Menu/Desktop shortcuts.');
if (!installerHook.includes('CreateShortcut "$2" "$INSTDIR\\${MAINBINARYNAME}.exe" "" "$INSTDIR\\${MAINBINARYNAME}.exe" 0')) fail('The pinned taskbar shortcut must use the main EXE embedded icon.');
if (!installerHook.includes('User Pinned\\TaskBar\\${PRODUCTNAME}.lnk') || !installerHook.includes('SHChangeNotify') || !installerHook.includes('0x00002000')) fail('The installer must refresh an existing ASKOZERO taskbar pin and notify Explorer so stale file-type icons are not retained.');
if (!installerHook.includes('SHChangeNotify(i 0x08000000')) fail('Explorer must receive a shell association refresh after updating the pin.');
const releaseBuilder = read('tools/build_release.ps1');
if (!releaseBuilder.includes('verify_installed_setup.ps1') || !releaseBuilder.includes('ASKOZERO-Setup-Smoke-')) {
  fail('The actual NSIS Setup must be silently installed and checked before it is published.');
}
if (!releaseBuilder.includes("$InstallerFileName") || !releaseBuilder.includes("'SHA256SUMS.txt'")) {
  fail('Release must publish one manifest-named Setup and its SHA-256 checksum, not a standalone or portable duplicate.');
}
if (releaseBuilder.includes('Compress-Archive') || releaseBuilder.includes('$portableZipStaging')) {
  fail('The standard release must not create a Portable ZIP.');
}
const main = read('src-tauri/src/lib.rs');
if (!main.includes('windows_shell::initialize_taskbar_identity()')) fail('AppUserModelID is not initialized at process startup.');
const runStart = main.indexOf('pub fn run()');
const identityCall = main.indexOf('windows_shell::initialize_taskbar_identity()', runStart);
const diagnosticsCall = main.indexOf('install_crash_diagnostics()', runStart);
if (runStart < 0 || identityCall < 0 || diagnosticsCall < 0 || identityCall > diagnosticsCall) fail('AppUserModelID must be set before diagnostics and before Tauri UI startup.');
if (!main.includes('app.default_window_icon().cloned()') || !main.includes('window.set_icon(icon)')) fail('Main Tauri window does not explicitly apply the embedded small icon.');
const buildScript = fs.readFileSync(path.join(root, 'src-tauri/build.rs'), 'utf8');
if (!buildScript.includes('WindowsAttributes::new()') || !buildScript.includes('.window_icon_path(\"icons/icon.ico\")')) fail('Windows executable icon must be explicitly embedded through tauri-build WindowsAttributes.');
if (!main.includes('windows_shell::apply_taskbar_window_icons(&window)')) fail('Main Tauri window does not explicitly apply and verify the native taskbar icon.');
const mainSetup = main.slice(main.indexOf('pub fn run()'));
const preShow = mainSetup.indexOf('windows_shell::apply_taskbar_window_icons(&window)');
const mainShow = mainSetup.indexOf('window.show()', preShow);
const postShow = mainSetup.indexOf('windows_shell::apply_taskbar_window_icons(&window)', preShow + 1);
if (preShow < 0 || mainShow < 0 || postShow < 0 || !(preShow < mainShow && mainShow < postShow)) fail('Main window must be icon-initialized while hidden, shown, and icon-verified again afterward.');
if (!main.includes('.icon(icon)') || !main.includes('windows_shell::apply_taskbar_window_icons(&window)')) fail('Secondary Live Workspace window does not explicitly apply the branded native icons.');
const detached = main.slice(main.indexOf('async fn detach_live_workspace'), main.indexOf('fn close_live_workspace_window'));
if (!detached.includes('.visible(false)')) fail('Detached Live Workspace must start hidden until its icon is assigned.');
const detachedBuild = detached.indexOf('.build()');
const detachedApply = detached.indexOf('apply_taskbar_window_icons', detachedBuild);
const detachedShow = detached.indexOf('window.show()', detachedBuild);
if (detachedBuild < 0 || detachedApply < 0 || detachedShow < 0 || detachedApply > detachedShow) fail('Detached Live Workspace must receive its native icon before it is shown.');
const shell = read('src-tauri/src/windows_shell.rs');
if (!shell.includes(`const APP_USER_MODEL_ID: &str = "${appId}"`)) fail('Windows AppUserModelID does not match the Tauri application identifier.');
if (!shell.includes('SetCurrentProcessExplicitAppUserModelID')) fail('Windows taskbar identity API is missing.');
if (!shell.includes('const WM_SETICON: u32 = 0x0080') || !shell.includes('const WM_GETICON: u32 = 0x007F')) fail('Explicit Win32 WM_SETICON/WM_GETICON handling is missing.');
if (!shell.includes('const ICON_BIG: usize = 1') || !shell.includes('const ICON_SMALL: usize = 0')) fail('Both ICON_BIG and ICON_SMALL must be assigned.');
if (!shell.includes('SendMessageW(target, WM_SETICON, ICON_BIG') || !shell.includes('SendMessageW(target, WM_SETICON, ICON_SMALL')) fail('Both Windows icon slots must be set on the actual/root HWND.');
if (!shell.includes('SendMessageW(root_hwnd, WM_GETICON, ICON_BIG') || !shell.includes('SendMessageW(root_hwnd, WM_GETICON, ICON_SMALL')) fail('Both native icon slots must be read back and verified on the root HWND.');
if (!shell.includes('SetClassLongPtrW(target, GCLP_HICON') || !shell.includes('SetClassLongPtrW(target, GCLP_HICONSM')) fail('Window class large and small icons must also be assigned for taskbar fallback paths.');
if (!shell.includes('LoadImageW(module, resource_name, IMAGE_ICON') || !shell.includes('TAURI_WINDOWS_APP_ICON_RESOURCE_ID: usize = 32_512')) fail('Native taskbar icons must load Tauri embedded PE resource ID 32512 directly from the running EXE.');
if (!shell.includes('relaunch_icon_resource(executable_path)') || !shell.includes('TAURI_WINDOWS_APP_ICON_RESOURCE_ID: i32 = 32_512') || !shell.includes('format!("{executable_path},-{TAURI_WINDOWS_APP_ICON_RESOURCE_ID}")')) fail('RelaunchIconResource must use Tauri resource ID 32512 in the Windows Shell negative-ID format.');
if (shell.includes('window.path().resource_dir()') || shell.includes('ASKOZERO.ico') || shell.includes('LR_LOADFROMFILE')) fail('Taskbar icon selection must not depend on a second installed ICO path.');
if (!shell.includes('SHGetPropertyStoreForWindow') || !shell.includes('PKEY_RELAUNCH_ICON') || !shell.includes('PKEY_APP_USER_MODEL_ID')) fail('Per-window Shell properties must set AppUserModelID and RelaunchIconResource so Explorer uses the branded taskbar/pinned icon.');
if (!shell.includes('PKEY_RELAUNCH_COMMAND') || !shell.includes('PKEY_RELAUNCH_DISPLAY_NAME') || !shell.includes('let relaunch_display_name = \"ASKOZERO AI Hub\"')) fail('The per-window Shell identity must set a matching relaunch command and ASKOZERO display name alongside the icon.');
if (!shell.includes('RelaunchIconResource') || !shell.includes('icon_resource')) fail('The explicit Shell relaunch icon path must identify the embedded ASKOZERO executable icon.');
if (!shell.includes('GetAncestor(hwnd, GA_ROOT)')) fail('Native icon loader must resolve the root/taskbar HWND instead of assuming every wrapper handle is the shell-visible window.');
if (!shell.includes('GetWindowThreadProcessId(hwnd, &mut window_pid)') || !shell.includes('GetCurrentProcessId()')) fail('Native HWND must be verified as belonging to the current ASKOZERO process.');
if (!shell.includes('GetModuleFileNameW(module')) fail('Icon diagnostics must identify the exact running executable path.');
if (!shell.includes('RelaunchIconResource')) fail('The window must explicitly identify the branded shell icon resource.');
if (!shell.includes('HICON_SLOTS_VERIFIED') || !shell.includes('TASKBAR_IDENTITY][ERROR')) fail('Icon diagnostics must distinguish native HICON assignment from Shell identity verification.');
if (!shell.includes('OnceLock<std::sync::Mutex<Option<BrandedIconCache>>>')) fail('A transient missing ICO must not permanently cache an icon-load failure.');
if (!read('src-tauri/Cargo.toml').includes('raw-window-handle = "0.6.2"')) fail('Windows native HWND access dependency is missing.');
if (!shell.includes('set_shell_window_identity(root_hwnd, &icon_cache.executable_path)')) fail('Per-window Shell taskbar identity must use the running executable path.');
const ico = fs.readFileSync(path.join(root, 'src-tauri/icons/icon.ico'));
if (ico.readUInt16LE(0) !== 0 || ico.readUInt16LE(2) !== 1) fail('ICO header is invalid.');
const count = ico.readUInt16LE(4);
const sizes = new Set();
for (let index = 0; index < count; index += 1) {
  const offset = 6 + index * 16;
  const width = ico.readUInt8(offset) || 256;
  const height = ico.readUInt8(offset + 1) || 256;
  const bytes = ico.readUInt32LE(offset + 8);
  const imageOffset = ico.readUInt32LE(offset + 12);
  if (bytes <= 0 || imageOffset + bytes > ico.length) fail(`ICO entry ${index} has an invalid image range.`);
  if (width === height) sizes.add(width);
}
for (const size of [16, 24, 32, 48, 64, 128, 256]) {
  if (!sizes.has(size)) fail(`ICO is missing ${size}x${size} image.`);
}
process.stdout.write('Windows taskbar identity, embedded EXE icon extraction, per-window AppUserModelID/RelaunchIconResource, hidden-before-show startup, root-HWND validation, native ICON_BIG/ICON_SMALL assignment and multi-resolution ICO contracts passed.\n');
