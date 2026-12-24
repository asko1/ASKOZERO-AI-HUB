const fs = require("node:fs");
const path = require("node:path");
const ts = require(require.resolve("typescript", { paths: [process.cwd()] }));
const sourcePath = path.join(process.cwd(), "src", "localization.ts");
const source = fs.readFileSync(sourcePath, "utf8");
const output = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const moduleObject = { exports: {} };
new Function("module", "exports", output)(moduleObject, moduleObject.exports);
const normalize = moduleObject.exports.normalizeAppMessageCount;
const cases = [
  [0, 0], [1, 1], [24, 24], [3.9, 3], [-1, 0],
  [NaN, 0], [Infinity, 0], [-Infinity, 0], ["7", 0], [null, 0], [undefined, 0],
  [Number.MAX_VALUE, Number.MAX_SAFE_INTEGER],
];
for (const [input, expected] of cases) {
  const actual = normalize(input);
  if (actual !== expected) {
    throw new Error(`normalizeAppMessageCount(${String(input)}) returned ${String(actual)}; expected ${String(expected)}`);
  }
}
console.log(`Message count normalization passed (${cases.length} cases).`);
