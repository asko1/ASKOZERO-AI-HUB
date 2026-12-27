const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const rust = fs.readFileSync(path.join(root, 'src-tauri/src/lib.rs'), 'utf8');
const dxgi = fs.readFileSync(path.join(root, 'src-tauri/src/native_dxgi.rs'), 'utf8');
const app = fs.readFileSync(path.join(root, 'src/App.tsx'), 'utf8');
const locale = fs.readFileSync(path.join(root, 'src/ui_localization.ts'), 'utf8');
const fail = (message) => { throw new Error(`[Build 102 DXGI] ${message}`); };

for (const token of ['CreateDXGIFactory1', 'CreateDXGIFactory\\0', 'LoadLibraryExW', 'LOAD_LIBRARY_SEARCH_SYSTEM32', 'vtable_method(factory, 12)', 'vtable_method(factory, 7)', 'vtable_method(adapter.0, 10)', 'vtable_method(adapter.0, 8)', 'DXGI 1.0 EnumAdapters/GetDesc fallback', 'dedicated_video_memory: usize']) {
  if (!dxgi.includes(token)) fail(`Native DXGI implementation missing ${token}`);
}
if (!rust.includes('spawn_blocking(native_dxgi::enumerate)') || !rust.includes('ASKOZERO_DXGI_ADAPTERS')) fail('CIM inventory is not receiving the native DXGI result.');
if (rust.includes('Add-Type -TypeDefinition') || rust.includes('PowerShell process bitness')) fail('DXGI still depends on PowerShell CodeDom or bitness diagnostics.');
if (!dxgi.includes('Native DXGI enumeration returned no adapters. Attempts:')) fail('Failure diagnostic does not include both native enumeration attempts.');
if (!rust.includes('API={2}')) fail('Successful adapter diagnostic does not identify which enumeration API supplied it.');
const buildInfo = fs.readFileSync(path.join(root, 'src/build_info.ts'), 'utf8');
if (!/export const APP_DEVELOPMENT_BUILD = \"\d+(?: R\d+)?\";/.test(buildInfo) || !app.includes("APP_DEVELOPMENT_BUILD") || !app.includes("from \"./build_info\";") || !app.includes('ui.developmentBuildLabel') || !app.includes('{APP_DEVELOPMENT_BUILD}')) fail('About page does not consume the central development build identifier.');
if (!app.includes('ui.mediaComputeBackendAutoStatus') || !app.includes('ui.mediaComputeBackendExplicitStatus')) fail('Backend status does not change with selection.');
for (const key of ['mediaComputeBackendAutoStatus', 'mediaComputeBackendExplicitStatus', 'developmentBuildLabel']) {
  const match = locale.match(new RegExp(`^\\s*${key}: \\[([^\\n]+)\\]`, 'm'));
  if (!match) fail(`Localization row missing for ${key}`);
  const values = [...match[1].matchAll(/"(?:\\.|[^"\\])*"/g)];
  if (values.length !== 15) fail(`${key} has ${values.length} locale values, expected 15`);
}
process.stdout.write('Native DXGI and diagnostics contracts passed.\n');
