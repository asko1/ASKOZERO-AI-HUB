const fs = require("node:fs");
const path = require("node:path");
const ts = require(require.resolve("typescript", { paths: [process.cwd()] }));
const source = fs.readFileSync(path.join(process.cwd(), "src", "App.tsx"), "utf8");
const start = source.indexOf("type ChatContentSegment =");
const end = source.indexOf("/** Conservative visual estimate only", start);
if (start < 0 || end < 0) throw new Error("Chat content classifier source block was not found");
const extracted = `${source.slice(start, end)}\nmodule.exports = { splitChatContent };`;
const output = ts.transpileModule(extracted, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const moduleObject = { exports: {} };
new Function("module", "exports", output)(moduleObject, moduleObject.exports);
const split = moduleObject.exports.splitChatContent;
const tests = [
  {
    name: "unlabelled bilingual poem remains prose",
    value: "```\nThe moon keeps watch above the street\nИ ветер шепчет у окна\nTwo languages in one heartbeat\n```",
    kind: "text",
  },
  {
    name: "mislabelled Python poem remains prose",
    value: "```python\nThe moon keeps watch above the street\nИ ветер шепчет у окна\nTwo languages in one heartbeat\n```",
    kind: "text",
  },
  {
    name: "explicit text fence remains prose",
    value: "```text\nfirst line\nвторая строка\n```",
    kind: "text",
  },
  {
    name: "Python function is shown as code",
    value: "```python\ndef greet(name):\n    print(f\"Hello, {name}\")\n```",
    kind: "code",
  },
  {
    name: "short Python statement is shown as code",
    value: "```python\nprint(\"Hello, world!\")\n```",
    kind: "code",
  },
  {
    name: "JavaScript declaration is shown as code",
    value: "```javascript\nconst answer = 42;\n```",
    kind: "code",
  },
];
for (const test of tests) {
  const segments = split(test.value);
  const actual = segments.find((segment) => segment.value.trim())?.kind;
  if (actual !== test.kind) {
    throw new Error(`${test.name}: expected ${test.kind}, received ${actual}`);
  }
}
console.log(`Chat code/prose classification passed (${tests.length} cases).`);
