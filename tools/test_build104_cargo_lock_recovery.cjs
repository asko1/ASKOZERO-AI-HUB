'use strict';

const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const fail = (message) => { throw new Error(`[Build 104 Cargo lock recovery] ${message}`); };

const helper = read('tools/ensure_cargo_lock.ps1');
for (const token of [
  "'metadata', '--locked', '--format-version', '1'",
  "'metadata', '--offline', '--format-version', '1'",
  "'metadata', '--format-version', '1'",
  'backupPath',
  'Restore-CargoLock',
  'повторно подтверждён через --locked',
]) {
  if (!helper.includes(token)) fail(`Shared lock recovery helper is missing ${token}.`);
}
if (!helper.includes('if ($currentCode -eq 0)')) fail('A current valid lock must be preserved without rewriting it.');
if (!helper.includes("Write-Host 'В локальном Cargo-кэше недостаточно данных")) fail('Offline-to-online fallback must be explicit.');
if (!helper.includes('finally')) fail('Backup cleanup must be guaranteed.');

for (const file of ['tools/build_test.ps1', 'tools/build_release.ps1']) {
  const source = read(file);
  if (!source.includes('tools\\ensure_cargo_lock.ps1')) fail(`${file} does not call the shared lock recovery helper.`);
}

const generator = read('tools/generate_build_locks.ps1');
if (!generator.includes('ensure_cargo_lock.ps1')) fail('Dependency lock generator does not use shared Cargo lock recovery.');
if (!generator.includes("@('metadata','--locked'")) fail('Dependency lock generator lost its final locked verification.');

const cargoToml = read('src-tauri/Cargo.toml');
if (!cargoToml.includes('raw-window-handle = "0.6.2"')) fail('Build 104 HWND dependency is missing from Cargo.toml.');

process.stdout.write('Build 104 Cargo lock recovery contract passed.\n');
