#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
function loadTypeScript() {
  try { return require('typescript'); } catch (_) {}
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    '/usr/local/lib/node_modules/typescript', '/usr/lib/node_modules/typescript',
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) { try { return require(candidate); } catch (_) {} }
  throw new Error('TypeScript compiler API is unavailable.');
}
const root = path.resolve(__dirname, '..');
const ts = loadTypeScript();
const file = path.join(root, 'src', 'ui_localization.ts');
const source = fs.readFileSync(file, 'utf8');
const output = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true },
  reportDiagnostics: true,
});
const diagnostics = (output.diagnostics || []).filter(d => d.category === ts.DiagnosticCategory.Error);
assert.equal(diagnostics.length, 0, diagnostics.map(d => ts.flattenDiagnosticMessageText(d.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(output.outputText, { module: moduleObject, exports: moduleObject.exports, Map, Object, Array });
const { UI_LOCALES, getAppUiCopy } = moduleObject.exports;
const english = getAppUiCopy('en');
// These exact English matches are intentional technical standards, product names,
// common loanwords/cognates, file formats, or short pronouns with the same spelling.
// A new identical English UI string must be reviewed and explicitly allow-listed.
const allowed = {
  pcm: ['voiceLabel','videoTab','runtimeCpu','mediaFrameLabel','videoChooseFile','videoFpsLabel','configurationLanguageModel','voicePiperModelLabel','voiceApiKeyEnvironmentLabel','voiceAudioWorkflowLabel','settingsImageBaseModelPlaceholder','llamaDeviceLabel','llamaKvCacheDefault','llamaMoeGpuCacheLabel','nameFieldLabel','apiProtocolLabel','likesPrefix','downloadsPrefix','openSourceLink','apiKeyEnvironmentLabel','connectionsCount','physicalCoresLabel','userRoleLabel','runtimeTokensUnit','runtimeModuleLabel','runtimeRamLocation','runtimeVramLocation','filesPrefix','runtimeRouteGpu','runtimeRouteHybrid','runtimeCpuOnly','runtimeArchitectureDense','runtimeArchitectureMoe','hardwareDriverLabel','hardwareWmiLabel','videoServerLabel','workspaceBrand','workflowLabel','gpuLayersLabel','chatYouLabel','localEngineLabel','endpointLabel'],
  ru: ['videoFpsLabel','hardwareWmiLabel'],
  fr: ['source','imageTab','promptLabel','runtimeCpu','runtimeArchitecture','trainingMessageCount','mediaModeLabel','mediaResolutionPortrait','videoFpsLabel','storageImages','storageAudio','storageExports','storageConfigurations','commonAuto','assistantDefaultName','runtimeModuleLabel','mediaKindImages','hardwareWmiLabel'],
  id: ['videoTab','runtimeCpu','mediaModeLabel','mediaModelLabel','videoFpsLabel','storageAudio','runtimeArchitectureMoe','hardwareDriverLabel','hardwareWmiLabel'],
  hi: ['runtimeCpu','monitorRam','videoFpsLabel','runtimeArchitectureMoe','hardwareWmiLabel'],
  es: ['runtimeCpu','videoFpsLabel','storageAudio','runtimeTokensUnit','chatErrorPrefix','hardwareWmiLabel'],
  ar: ['videoFpsLabel','hardwareWmiLabel'],
  bn: ['runtimeCpu','videoFpsLabel','llamaMoeGpuCacheLabel','runtimeArchitectureMoe','hardwareWmiLabel'],
  pt: ['runtimeCpu','videoFpsLabel','downloadsPrefix','runtimeTokensUnit','hardwareWmiLabel'],
  ur: ['runtimeCpu','videoFpsLabel','runtimeArchitectureMoe','hardwareWmiLabel'],
  de: ['chatTitle','trainingTitle','videoTab','runtimeCpu','mediaEngineLabel','videoFpsLabel','storageVideos','storageAudio','voiceOptional','nameFieldLabel','downloadsPrefix','runtimeArchitectureMoe','hardwareWmiLabel'],
  ja: ['runtimeCpu','videoFpsLabel','hardwareWmiLabel'],
  zh: ['runtimeCpu','videoFpsLabel','hardwareWmiLabel'],
  arz: ['videoFpsLabel','hardwareWmiLabel'],
};
// The literal loopback URL is intentionally identical in every locale: it is a
// machine-readable endpoint example, not prose that should be translated.
for (const locale of UI_LOCALES) {
  if (locale !== 'en') allowed[locale] = [...(allowed[locale] || []), 'localEndpointPlaceholder', 'monitorRam'];
}
const locSource = fs.readFileSync(path.join(root, 'src', 'localization.ts'), 'utf8');
const locOutput = ts.transpileModule(locSource, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true },
  reportDiagnostics: true,
});
const locDiagnostics = (locOutput.diagnostics || []).filter(d => d.category === ts.DiagnosticCategory.Error);
assert.equal(locDiagnostics.length, 0, locDiagnostics.map(d => ts.flattenDiagnosticMessageText(d.messageText, '\n')).join('\n'));
const locModule = { exports: {} };
vm.runInNewContext(locOutput.outputText, { module: locModule, exports: locModule.exports, Map, Object, Array });
const shellAllowed = {
  zh:['telegram'], hi:['telegram'], es:['nav.chat','telegram','firstRun.hardware','actions.error'], ar:['telegram'],
  fr:['version','telegram'], bn:['telegram'], pt:['nav.chat','telegram','firstRun.hardware'], id:['nav.chat','telegram'],
  ur:['telegram'], ru:['telegram'], de:['nav.chat','nav.training','telegram','firstRun.hardware','version'], ja:['telegram'],
  pcm:['telegram','version'], arz:['telegram'],
};
// `FAQ` is an intentionally universal navigation label, as requested; it is
// not untranslated prose. Keep the exception scoped to this single shell key.
for (const locale of UI_LOCALES) {
  if (locale !== 'en') shellAllowed[locale] = [...(shellAllowed[locale] || []), 'nav.help'];
}
const domainAllowed = {
  es:['audioCategory'], fr:['imageCategory','audioCategory','kinds.workflow'],
  pt:['toneMeme','kinds.workflow'], id:['videoCategory','audioCategory','toneMeme'],
  de:['audioCategory','detailsLabel','toneMeme','kinds.workflow'],
  pcm:['videoCategory','audioCategory','kinds.model','kinds.llm_server'],
};
function placeholders(value) { return [...value.matchAll(/\{([A-Za-z][A-Za-z0-9_]*)\}/g)].map(x => x[1]).sort().join('|'); }
let duplicateCount = 0;
for (const locale of UI_LOCALES) {
  const copy = getAppUiCopy(locale);
  assert.deepEqual(Object.keys(copy).sort(), Object.keys(english).sort(), `${locale}: key parity`);
  for (const [key, enValue] of Object.entries(english)) {
    const value = copy[key];
    assert.equal(typeof value, 'string', `${locale}/${key}: value must be text`);
    assert.ok(value.trim().length > 0, `${locale}/${key}: empty translation`);
    assert.equal(placeholders(value), placeholders(enValue), `${locale}/${key}: placeholder mismatch`);
    if (locale !== 'en' && value === enValue) {
      duplicateCount++;
      assert.ok((allowed[locale] || []).includes(key), `${locale}/${key}: untranslated English copy needs review`);
    }
  }
}
function flatten(value, prefix = '') {
  return Object.entries(value || {}).flatMap(([key, item]) => {
    const full = prefix ? `${prefix}.${key}` : key;
    return item && typeof item === 'object' ? flatten(item, full) : [[full, String(item)]];
  });
}
function verifyNestedCatalog(name, getter, allowedMap) {
  const base = Object.fromEntries(flatten(getter('en')));
  let duplicates = 0;
  for (const locale of UI_LOCALES) {
    const current = Object.fromEntries(flatten(getter(locale)));
    assert.deepEqual(Object.keys(current).sort(), Object.keys(base).sort(), `${name}/${locale}: structural key parity`);
    for (const [key, enValue] of Object.entries(base)) {
      const value = current[key];
      assert.ok(value.trim().length > 0, `${name}/${locale}/${key}: empty translation`);
      assert.equal(placeholders(value), placeholders(enValue), `${name}/${locale}/${key}: placeholder mismatch`);
      if (locale !== 'en' && value === enValue) {
        duplicates++;
        assert.ok((allowedMap[locale] || []).includes(key), `${name}/${locale}/${key}: untranslated English copy needs review`);
      }
    }
  }
  return duplicates;
}
const shellDuplicates = verifyNestedCatalog('application shell', locale => locModule.exports.getAppShellCopy(locale), shellAllowed);
const sidebarDuplicates = verifyNestedCatalog('sidebar', locale => locModule.exports.getAppSidebarCopy(locale), {});
const domainDuplicates = verifyNestedCatalog('domain catalog', locale => locModule.exports.getAppCopy(locale), domainAllowed);
process.stdout.write(`UI locale quality passed: ${UI_LOCALES.length} locales, ${Object.keys(english).length} UI keys each; shell, sidebar and domain catalogs also checked. ${duplicateCount + shellDuplicates + sidebarDuplicates + domainDuplicates} explicitly reviewed technical/cognate matches; placeholder parity verified.\n`);
