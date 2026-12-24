const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require(require.resolve('typescript', { paths: [process.cwd()] }));

const source = fs.readFileSync('src/model_discovery.ts', 'utf8');
const result = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  reportDiagnostics: true,
});
const errors = (result.diagnostics ?? []).filter((item) => item.category === ts.DiagnosticCategory.Error);
assert.equal(errors.length, 0, errors.map((item) => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n'));

const moduleObject = { exports: {} };
new Function('module', 'exports', result.outputText)(moduleObject, moduleObject.exports);
const selectDraft = moduleObject.exports.getDiscoveredLlmProfileDraft;
assert.equal(typeof selectDraft, 'function');

const asset = (kind, name, format, path = `C:/AI/${name}.${format}`) => ({
  kind, name, format, path, status: 'normal', details: '',
});

// A Flux GGUF and sd-cli are image-generation assets, never an LLM draft.
const fluxOnly = [
  asset('image_engine', 'sd-cli', 'exe', 'C:/AI/sd-cli.exe'),
  asset('model', 'flux1-schnell-Q4_K_S', 'gguf'),
];
assert.equal(selectDraft(fluxOnly, 'Local model'), null);

// An unrelated LLM server may be drafted, but Flux must never be attached to it.
const llamaWithFlux = [
  asset('llm_server', 'llama-server', 'exe', 'C:/AI/llama-server.exe'),
  asset('model', 'flux1-schnell-Q4_K_S', 'gguf'),
];
const llamaDraft = selectDraft(llamaWithFlux, 'Local model');
assert.equal(llamaDraft.providerId, 'llama_cpp');
assert.equal(llamaDraft.serverPath, 'C:/AI/llama-server.exe');
assert.equal(llamaDraft.modelPath, '');
assert.equal(llamaDraft.model, '');

// A non-image GGUF is only staged as an unsaved LLM profile candidate.
const qwen = asset('model', 'Qwen3-8B-Instruct-Q4_K_M', 'gguf');
const qwenDraft = selectDraft([qwen], 'Local model');
assert.equal(qwenDraft.providerId, 'llama_cpp');
assert.equal(qwenDraft.modelPath, qwen.path);

// Safetensors/CKPT image or training weights are not assigned to an API profile.
assert.equal(selectDraft([asset('model', 'some-model', 'safetensors')], 'Local model'), null);
assert.equal(selectDraft([asset('model', 'stable-diffusion-xl', 'gguf')], 'Local model'), null);

// Ollama is represented by its native API and no guessed model/engine paths.
const ollamaDraft = selectDraft([asset('llm_server', 'ollama', 'exe', 'C:/AI/ollama.exe'), ...fluxOnly], 'Local model');
assert.equal(ollamaDraft.providerId, 'ollama');
assert.equal(ollamaDraft.apiProtocol, 'ollama_native');
assert.equal(ollamaDraft.baseUrl, '');
assert.equal(qwenDraft.baseUrl, '');
assert.equal(ollamaDraft.modelPath, '');
assert.equal(ollamaDraft.serverPath, '');

process.stdout.write('Model discovery draft contract passed: 6 scenarios.\n');
