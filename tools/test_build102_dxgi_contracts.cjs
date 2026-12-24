const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const rust = fs.readFileSync(path.join(root, 'src-tauri/src/lib.rs'), 'utf8');
const app = fs.readFileSync(path.join(root, 'src/App.tsx'), 'utf8');
const locale = fs.readFileSync(path.join(root, 'src/ui_localization.ts'), 'utf8');
const fail = (message) => { throw new Error(`[Build 102 DXGI] ${message}`); };

for (const token of ['CreateDXGIFactory1', 'CreateDXGIFactory', 'IDXGIFactory1Flat', 'IDXGIFactoryFlat', 'EnumAdapters1(', 'EnumAdapters(', 'HrDescription(hr)', 'DedicatedVideoMemory.ToUInt64()', 'DXGI 1.0 EnumAdapters/GetDesc fallback']) {
  if (!rust.includes(token)) fail(`DXGI implementation missing ${token}`);
}
if (rust.includes('if (hr < 0 || adapter == null) break')) fail('Unexpected HRESULTs are still silently discarded.');
if (!rust.includes('No DXGI adapters were returned by either enumeration API')) fail('Failure diagnostic does not include both enumeration attempts.');
if (!rust.includes('API={2}')) fail('Successful adapter diagnostic does not identify which enumeration API supplied it.');
const buildInfo = fs.readFileSync(path.join(root, 'src/build_info.ts'), 'utf8');
if (!/export const APP_DEVELOPMENT_BUILD = \"\d+\";/.test(buildInfo) || !app.includes('import { APP_DEVELOPMENT_BUILD } from \"./build_info\";') || !app.includes('ui.developmentBuildLabel') || !app.includes('{APP_DEVELOPMENT_BUILD}')) fail('About page does not consume the central development build identifier.');
if (!app.includes('ui.mediaComputeBackendAutoStatus') || !app.includes('ui.mediaComputeBackendExplicitStatus')) fail('Backend status does not change with selection.');
for (const key of ['mediaComputeBackendAutoStatus', 'mediaComputeBackendExplicitStatus', 'developmentBuildLabel']) {
  const match = locale.match(new RegExp(`^\\s*${key}: \\[([^\\n]+)\\]`, 'm'));
  if (!match) fail(`Localization row missing for ${key}`);
  const values = [...match[1].matchAll(/"(?:\\.|[^"\\])*"/g)];
  if (values.length !== 15) fail(`${key} has ${values.length} locale values, expected 15`);
}
process.stdout.write('Build 102 DXGI and diagnostics contracts passed.\n');
