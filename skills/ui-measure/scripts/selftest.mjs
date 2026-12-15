#!/usr/bin/env node
// Self-test: run the layout, interaction and load-jump scripts on fixtures/planted-bugs.html and compare with
// fixtures/expected.json. Passes only if every planted bug is found, nothing else lands in the proven lane, and no
// "quiet" look-alike is reported by its check. Run it after any change to a script.
// Usage: node selftest.mjs [--out <dir>]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { HERE, args, outDir } from "./lib.mjs";

const a = args();
const page = path.join(HERE, "..", "fixtures", "planted-bugs.html");
const exp = JSON.parse(fs.readFileSync(path.join(HERE, "..", "fixtures", "expected.json"), "utf8"));
const out=outDir(a.out || fs.mkdtempSync(path.join(os.tmpdir(),"ui-measure-selftest-")),"selftest");
const run = (script, extra) => {
  const r = spawnSync(process.execPath, [path.join(HERE, script), page, "--out", out, ...extra], { encoding: "utf8" });
  if (r.status !== 0) { console.error(r.stdout, r.stderr); console.error(`✗ ${script} failed to run`); process.exit(r.status || 1); }
};
console.log("running layout.mjs …"); run("layout.mjs", ["--widths", "320,390,768,1366", "--no-shots"]);
console.log("running interact.mjs …"); run("interact.mjs", ["--devices", "iphone,laptop", "--max", "40"]);
console.log("running shift.mjs …"); run("shift.mjs", ["--devices", "iphone"]);
const all = ["layout.json", "interact.json", "shift.json"].flatMap(f => JSON.parse(fs.readFileSync(path.join(out, f), "utf8")).findings);
const findings = all.filter(f => f.lane === "proven");
const idOf = f => (/#([\w-]+)/.exec(f.path || "") || [])[1] || "";
let ok = true;
console.log("\nplanted bugs:");
for (const e of exp.find) {
  const hit = all.find(f => f.check === e.check && idOf(f) === e.id && f.lane === e.lane && f.reproduced === true && f.proof && fs.existsSync(f.proof) && Object.values(f.proofs || {}).every(p=>p && fs.existsSync(p)));
  console.log(`  ${hit ? "✓" : "✗"} ${e.check.padEnd(22)} #${e.id} [${e.lane}]${hit ? `  (${hit.at.join(",")})` : "  NOT FOUND"}`);
  if (!hit) ok = false;
}
const allowed = f => exp.alsoAllowed.some(e => e.check === f.check && (!e.inside || String(f.label).includes(e.inside) || String(f.path).includes(e.inside))
  && (!e.detailHas || Object.values(f.details || {}).some(d => String(d).includes(e.detailHas))));
const extra = findings.filter(f => !exp.find.some(e => f.check === e.check && idOf(f) === e.id) && !allowed(f));
console.log(`\nfalse alarms in the proven lane: ${extra.length}`);
for (const f of extra) console.log(`  ✗ ${f.check} ${f.label} — ${f.details[f.at[0]]}`);
if (extra.length) ok = false;
const loud = (exp.quiet || []).flatMap(e => all.filter(f => f.check === e.check && (idOf(f) === e.id || String(f.label).includes("#" + e.id))).map(f => [e, f]));
console.log(`look-alikes reported by their own check: ${loud.length}`);
for (const [e, f] of loud) console.log(`  ✗ ${e.check} #${e.id} [${f.lane}] — ${f.details[f.at[0]]}`);
if (loud.length) ok = false;
if (ok) {
  console.log("Original suite passed. Checking outcome, coverage and review fixtures.");
  const more=spawnSync(process.execPath,[path.join(HERE,"regression.mjs"),"--out",path.join(out,"regression")],{stdio:"inherit"});
  ok=more.status===0;
}
console.log(`\n${ok ? "PASS" : "FAIL"}  (reports in ${out})`);
process.exit(ok ? 0 : 1);
