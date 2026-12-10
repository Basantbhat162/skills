#!/usr/bin/env node
// Self-test: run the layout and interaction scripts on fixtures/planted-bugs.html and compare with fixtures/expected.json.
// Passes only if every planted bug is found and nothing else lands in the proven lane. Run it after any change to a script.
// Usage: node selftest.mjs [--out <dir>]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { HERE, args } from "./lib.mjs";

const a = args();
const page = path.join(HERE, "..", "fixtures", "planted-bugs.html");
const exp = JSON.parse(fs.readFileSync(path.join(HERE, "..", "fixtures", "expected.json"), "utf8"));
const out = a.out || fs.mkdtempSync(path.join(os.tmpdir(), "ui-measure-selftest-"));
const run = (script, extra) => {
  const r = spawnSync(process.execPath, [path.join(HERE, script), page, "--out", out, ...extra], { encoding: "utf8" });
  if (r.status !== 0) { console.error(r.stdout, r.stderr); console.error(`✗ ${script} failed to run`); process.exit(r.status || 1); }
};
console.log("running layout.mjs …"); run("layout.mjs", ["--widths", "320,390,768,1366", "--no-shots"]);
console.log("running interact.mjs …"); run("interact.mjs", ["--devices", "iphone,laptop", "--max", "40"]);
const all = [
  ...JSON.parse(fs.readFileSync(path.join(out, "layout.json"), "utf8")).findings,
  ...JSON.parse(fs.readFileSync(path.join(out, "interact.json"), "utf8")).findings,
];
const findings = all.filter(f => f.lane === "proven");
const idOf = f => (/#([\w-]+)/.exec(f.path || "") || [])[1] || "";
let ok = true;
console.log("\nplanted bugs:");
for (const e of exp.find) {
  const hit = all.find(f => f.check === e.check && idOf(f) === e.id && f.lane === e.lane && f.reproduced !== false);
  console.log(`  ${hit ? "✓" : "✗"} ${e.check.padEnd(22)} #${e.id} [${e.lane}]${hit ? `  (${hit.at.join(",")})` : "  NOT FOUND"}`);
  if (!hit) ok = false;
}
const allowed = f => exp.alsoAllowed.some(e => e.check === f.check && (!e.inside || String(f.label).includes(e.inside) || String(f.path).includes(e.inside))
  && (!e.detailHas || Object.values(f.details || {}).some(d => String(d).includes(e.detailHas))));
const extra = findings.filter(f => !exp.find.some(e => f.check === e.check && idOf(f) === e.id) && !allowed(f));
console.log(`\nfalse alarms in the proven lane: ${extra.length}`);
for (const f of extra) console.log(`  ✗ ${f.check} ${f.label} — ${f.details[f.at[0]]}`);
if (extra.length) ok = false;
console.log(`\n${ok ? "PASS" : "FAIL"}  (reports in ${out})`);
process.exit(ok ? 0 : 1);
