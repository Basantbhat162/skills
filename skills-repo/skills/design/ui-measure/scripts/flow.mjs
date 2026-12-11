#!/usr/bin/env node
// Run a short task the way a person would (choose a product, press Pay with a field left empty, type a wrong number),
// at several sizes. After every step it records where focus is, whether it sits under a bar, which messages show,
// and a screenshot. Nothing is submitted: requests other than GET are blocked.
// Usage: node flow.mjs <url-or-file> --steps flow.json --out <dir> [--devices iphone,tablet,laptop] [--hide sel]
// flow.json: {"name": "pay with no ID", "steps": [{"tap": "text=Weekly Pass"}, {"tap": "role=button[name=/^pay/i]"},
//             {"expect": "css=#user_id", "focused": true, "visible": true, "label": "the ID box gets focus and shows"}]}
import fs from "node:fs";
import path from "node:path";
import { args, list, targetUrl, outDir, save, launch, openPage, device, runSteps, slug } from "./lib.mjs";

const a = args();
try {
  const url = targetUrl(a._[0]);
  if (!a.steps) throw new Error("Give --steps <flow.json>.");
  const flow = JSON.parse(fs.readFileSync(a.steps, "utf8"));
  const steps = Array.isArray(flow) ? flow : flow.steps, name = flow.name || path.basename(a.steps, ".json");
  const devs = (list(a.devices).length ? list(a.devices) : ["iphone", "tablet", "laptop"]).map(device);
  const esc = t => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const out = outDir(a.out || "ui-measure-out", new RegExp(`^flow-${esc(slug(name))}-(${devs.map(d => esc(d.name)).join("|")})-`));
  const browser = await launch();
  const results = [];
  for (const d of devs) {
    const { ctx, page, log } = await openPage(browser, url, d, { hide: list(a.hide) });
    const shotDir = path.join(out, "proof");
    const r = await runSteps(page, d, steps, { shotDir, prefix: `flow-${slug(name)}-${d.name}` });
    await ctx.close();
    const failed = r.filter(x => x.pass === false || x.error || x.coveredAtTap);
    results.push({ device: d.name, steps: r, blockedRequests: log.blocked.length, navigations: log.navigations.map(n => n.url) });
    console.log(`${d.name}: ${r.length} steps, ${failed.length ? `${failed.length} problem(s): ` + failed.map(x => `step ${x.i} ${x.error || (x.coveredAtTap ? `tap hit ${x.hit} instead` : `expectation failed: ${x.step.label || x.step.expect}`)}`).join("; ") : "all as expected"}`);
  }
  await browser.close();
  save(path.join(out, `flow-${slug(name)}.json`), { tool: "ui-measure/flow", url, name, when: new Date().toISOString(), results });
  console.log(`\nfull report: ${path.join(out, `flow-${slug(name)}.json`)}`);
} catch (e) { console.error(e.message); process.exit(e.code === "NO_PLAYWRIGHT" || e.code === "NO_BROWSER" ? 2 : 1); }
