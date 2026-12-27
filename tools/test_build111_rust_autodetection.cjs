'use strict';

const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const fail = (message) => { throw new Error(`[Build 111 Rust auto-detection] ${message}`); };

const resolver = read('tools/resolve_rust_toolchain.ps1');
if (!resolver.includes('[AllowEmptyCollection()]')) fail('Rust path collector must accept empty candidate lists during discovery.');
for (const token of [
  'Get-RustEnvironmentValues',
  "Get-RustEnvironmentValues -Name 'CARGO_HOME'",
  "Get-RustEnvironmentValues -Name 'RUSTUP_HOME'",
  "Get-RustEnvironmentValues -Name 'Path'",
  'HKCU:\\Environment',
  'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Environment',
  '[System.IO.DriveInfo]::GetDrives()',
  "Get-Command 'cargo.exe' -CommandType Application",
  "Get-Command 'rustup.exe' -CommandType Application",
  "'rustup.exe'",
  "'cargo.exe'",
  '$env:CARGO_HOME = $cargoHome',
  '$env:RUSTUP_HOME = $rustupHome',
  "$ErrorActionPreference = 'Continue'",
  "& $rustupPath '--version' 2>&1 | Out-String",
  '$rustupExitCode = $LASTEXITCODE',
  'previousVersionErrorActionPreference',
]) {
  if (!resolver.includes(token)) fail(`Automatic toolchain resolver is missing ${token}.`);
}

for (const file of ['tools/build_release.ps1', 'tools/build_test.ps1']) {
  const source = read(file);
  if (!source.includes('resolve_rust_toolchain.ps1')) fail(`${file} does not load the shared Rust resolver.`);
  if (!source.includes('Initialize-RustToolchain -ProjectRoot $Root')) fail(`${file} does not initialize Rust before running build commands.`);
  if (!source.includes("'-CargoPath', $rustToolchain.CargoPath")) fail(`${file} does not pass the resolved Cargo path to the Cargo.lock child process.`);
  if (!source.includes("'-RustupHome', $rustToolchain.RustupHome")) fail(`${file} does not pass RUSTUP_HOME explicitly to the Cargo.lock child process.`);
}

const helper = read('tools/ensure_cargo_lock.ps1');
if (!helper.includes('[string]$CargoPath =')) fail('Cargo.lock helper does not accept a resolved Cargo executable.');
if (!helper.includes('& $rustToolchain.CargoPath @Arguments')) fail('Cargo.lock helper must invoke the exact resolved cargo.exe path.');
if (!helper.includes('Initialize-RustToolchain -ProjectRoot $Root')) fail('Standalone Cargo.lock helper invocation must still auto-discover Rust.');

const generator = read('tools/generate_build_locks.ps1');
if (!generator.includes("'-CargoPath', $rustToolchain.CargoPath")) fail('Lock generator does not pass its discovered Cargo path into the shared helper.');

const rust = read('src-tauri/src/lib.rs');
if (!rust.includes('use tauri_plugin_dialog::DialogExt;')) fail('DialogExt import compile fix is missing.');
if (!rust.includes('Path::new(name.as_ref())')) fail('Cow<str> path conversion compile fix is missing.');
if (!rust.includes('let target_for_create = target.clone();')) fail('Moved PathBuf compile fix is missing.');

process.stdout.write('Build 111 Rust auto-detection and Cargo child-process contract passed.\n');
