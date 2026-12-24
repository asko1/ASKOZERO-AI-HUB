#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');

function loadTypeScript() {
  try { return require('typescript'); } catch (_) { /* use global installation */ }
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    path.resolve(path.dirname(process.execPath), '..', 'node_modules', 'typescript'),
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) {
    try { return require(candidate); } catch (_) { /* try next */ }
  }
  throw new Error('TypeScript compiler API is unavailable.');
}

const ts = loadTypeScript();
const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'src', 'localization.ts'), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const moduleObject = { exports: {} };
new Function('module', 'exports', js)(moduleObject, moduleObject.exports);
const api = moduleObject.exports;
const expected = {
  en: 'en-US', zh: 'zh-CN', hi: 'hi-IN', es: 'es-ES', ar: 'ar', fr: 'fr-FR',
  bn: 'bn-BD', pt: 'pt-BR', id: 'id-ID', ur: 'ur-PK', ru: 'ru-RU', de: 'de-DE',
  ja: 'ja-JP', pcm: 'en-NG', arz: 'ar-EG',
};

for (const [language, intlLocale] of Object.entries(expected)) {
  if (api.getIntlLocale(language) !== intlLocale) throw new Error(`${language}: incorrect Intl locale`);
  const number = api.formatAppNumber(1234567.89, language);
  if (!number || /NaN|Infinity|undefined/.test(number)) throw new Error(`${language}: invalid number formatting: ${number}`);
  const date = api.formatAppDateTime(1700000000000, language);
  const time = api.formatAppTime(1700000000000, language);
  if (!date || date === '—' || !time || time === '—') throw new Error(`${language}: date/time formatting failed`);
  if (api.getAppDirection(language) !== (['ar', 'ur', 'arz'].includes(language) ? 'rtl' : 'ltr')) {
    throw new Error(`${language}: incorrect text direction`);
  }
}
if (api.getIntlLocale('unknown') !== 'en-US') throw new Error('Unknown locale must fall back to en-US');
if (api.formatAppNumber(Number.NaN, 'ru') !== '—') throw new Error('Invalid numbers must use the safe placeholder');
if (api.formatAppDateTime(Number.NaN, 'ar') !== '—') throw new Error('Invalid dates must use the safe placeholder');

const shells = source.slice(source.indexOf('export const APP_SHELL_COPY:'), source.indexOf('export function getAppShellCopy'));
const stale = /(?:translations are being completed|translation.{0,30}(?:in progress|being completed)|перевод.{0,40}(?:продолжается|завершен)|翻译仍在完善|لسه بنكمّل ترجمة|We still dey complete translation)/i;
if (shells.includes("localizationNote")) throw new Error("The About localization progress banner must be removed from every locale.");
if (!shells.includes("aboutEyebrow") && !shells.includes("aboutTitle")) throw new Error("The About section copy must remain available.");
process.stdout.write('Locale formatting passed for 15 languages (number/date/time/direction); About localization progress banner is absent.\n');
