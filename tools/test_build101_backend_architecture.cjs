const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (name) => fs.readFileSync(path.join(root, name), 'utf8');
const fail = (message) => { throw new Error(`[Build 101 backend architecture] ${message}`); };

function quotedIds(block) {
  return [...block.matchAll(/["']([a-z][a-z0-9_]*)["']/g)].map((match) => match[1]);
}

const ts = read('src/compute_backends.ts');
const tsBlock = ts.match(/COMPUTE_BACKEND_IDS\s*=\s*\[([\s\S]*?)\]\s+as const/);
if (!tsBlock) fail('TypeScript canonical backend identifier list is missing.');
const tsIds = quotedIds(tsBlock[1]);

const py = read('python/compute_backends.py');
const pyBlock = py.match(/BACKEND_CATALOG:\s*tuple\[dict\[str, Any\], \.\.\.\]\s*=\s*\(([\s\S]*?)\n\)/);
if (!pyBlock) fail('Python backend catalog is missing.');
const pyIds = [...pyBlock[1].matchAll(/\{"id":\s*"([a-z][a-z0-9_]*)"/g)].map((match) => match[1]);

const rust = read('src-tauri/src/compute_backends.rs');
const rustBlock = rust.match(/const BACKEND_IDS:\s*&\[&str\]\s*=\s*&\[([\s\S]*?)\];/);
if (!rustBlock) fail('Rust backend identifier list is missing.');
const rustIds = quotedIds(rustBlock[1]);

const sorted = (values) => [...values].sort();
const same = (left, right) => JSON.stringify(sorted(left)) === JSON.stringify(sorted(right));
if (!same(tsIds, pyIds)) fail(`TypeScript/Python backend IDs differ: TS=${tsIds.join(',')} Python=${pyIds.join(',')}`);
if (!same(tsIds, rustIds)) fail(`TypeScript/Rust backend IDs differ: TS=${tsIds.join(',')} Rust=${rustIds.join(',')}`);
if (new Set(tsIds).size !== tsIds.length) fail('Duplicate backend IDs found.');

const app = read('src/App.tsx');
if (!app.includes('IMAGE_BACKEND_OPTIONS.map')) fail('Media Studio does not render the image backend preference list.');
if (!app.includes('normalizeComputeBackend(config.image.computeBackend)')) fail('Persisted backend value is not normalized before rendering.');
if (!app.includes('ui.mediaComputeBackendTooltip')) fail('Backend selector is missing its localized compatibility explanation.');
if (!app.includes('ui.mediaComputeBackendAutoStatus') || !app.includes('ui.mediaComputeBackendExplicitStatus')) fail('Backend selector status is not reactive to Auto vs explicit selection.');
const buildInfo = read('src/build_info.ts');
if (!/export const APP_DEVELOPMENT_BUILD = \"\d+(?: R\d+)?\";/.test(buildInfo)) fail('Central development build identifier is missing or invalid.');
if (!app.includes("APP_DEVELOPMENT_BUILD") || !app.includes("from \"./build_info\";") || !app.includes('ui.developmentBuildLabel') || !app.includes('{APP_DEVELOPMENT_BUILD}')) fail('About page does not consume the central development build identifier.');
if (!app.includes('useVulkan: false')) fail('Changing the new selector does not clear the legacy Vulkan override.');

const types = read('src/types.ts');
if (!types.includes('computeBackend: ComputeBackendRequest')) fail('ImageSettings does not use the canonical backend request type.');
if (!types.includes('computeBackend: "auto"')) fail('New image settings must default to Auto.');

if (!py.includes('def resolve_engine_backend_request(')) fail('Python engine-scoped backend request resolver is missing.');
if (!py.includes('def build_engine_backend_report(')) fail('Python engine-scoped capability report is missing.');
if (!py.includes('vendorInferenceUsed')) fail('Capability report must state that vendor inference is not used.');
if (!py.includes('selectable = advertised or (marker_observed and observed == {backend_id})')) fail('Multi-backend build markers must not be presented as uniquely selectable.');
if (!py.includes('engine-managed')) fail('Auto does not delegate to the engine.');
if (!py.includes('rocm_hip') || !py.includes('getattr(version, \"hip\"')) fail('PyTorch ROCm/HIP runtime identification is missing.');

const imageRuntime = read('python/image_runtime.py');
if (!imageRuntime.includes('class LocalImageEngine')) fail('Vendor-neutral image engine adapter was not introduced.');
if (!imageRuntime.includes('LocalVulkanEngine = LocalImageEngine')) fail('The legacy image runtime import alias was not preserved.');
if (imageRuntime.includes('self.use_vulkan = True')) fail('Vulkan must not be a default image backend.');

const tauriTasks = read('src-tauri/src/tasks.rs');
if (!tauriTasks.includes('crate::compute_backends::normalize_backend_id')) fail('Rust task launch does not use the shared backend identifier validator.');
if (!read('src-tauri/src/lib.rs').includes('mod compute_backends;')) fail('Rust compute backend module is not registered.');

const spec = read('python/az_worker.spec');
const tauriConfig = read('src-tauri/tauri.conf.json');
const release = read('tools/build_release.ps1');
const verifier = read('tools/verify_release_worker.py');
for (const [label, source] of [['PyInstaller spec', spec], ['Frozen Worker verifier', verifier]]) {
  if (!source.includes('compute_backends.py')) fail(`${label} omits compute_backends.py.`);
}
if (!tauriConfig.includes('"../python/runtime_bundle/az_worker/": "python-runtime/az_worker/"')) fail('Tauri resources omit the explicitly mapped frozen Worker runtime directory.');
if (tauriConfig.includes('"../python/compute_backends.py"')) fail('Tauri resources duplicate compute_backends.py outside the frozen Worker.');
if (release.includes("python\\compute_backends.py')")) fail('Release staging duplicates compute_backends.py outside the frozen Worker.');
if (!tauriConfig.includes('"../python/lora_adapter_tools.py": "python/lora_adapter_tools.py"')) fail('Tauri resources omit the separately launched LoRA adapter tool.');

const docs = read('docs/ADAPTER_ARCHITECTURE.md');
if (!docs.includes('not a global backend ranking')) fail('Architecture docs do not explicitly prohibit global backend priority.');
if (!docs.includes('Auto delegates to the selected engine/runtime')) fail('Architecture docs do not define engine-owned Auto.');

process.stdout.write('Build 101 backend architecture contract passed.\n');
