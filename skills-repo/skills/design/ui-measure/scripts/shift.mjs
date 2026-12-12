#!/usr/bin/env node
// Load jumps: open the page on a slow phone network (slow 4G) with a 4x slower processor, and record every layout
// shift, that is content that moves by itself while the page loads. Each size is loaded as a new visitor and again as a
// returning visitor (same cookies and storage), twice each; a shift seen in both loads of a kind is reproduced.
// Usage: node shift.mjs <url-or-file> --out <dir> [--devices iphone,tablet,laptop] [--hide sel]
//        [--quiet-ms 2500] [--max-ms 20000]
import path from "node:path";
import { pathToFileURL } from "node:url";
import { args, list, targetUrl, outDir, save, launch, openPage, device, proofShot, evidence, group } from "./lib.mjs";

const SLOW_4G = { offline: false, latency: 150, downloadThroughput: 1.6 * 1024 * 1024 / 8, uploadThroughput: 750 * 1024 / 8 };

// recorded from the first moment of the page; each entry keeps what moved, from where to where
const RECORD = () => {
  window.__umShifts = [];
  try {
    new PerformanceObserver(l => {
      for (const e of l.getEntries()) {
        // no tap or key press is sent while the page loads (there is no --state here for that reason), so every shift
        // counts; phone emulation marks shifts as "after input" even when there was none, so that flag is not used
        window.__umShifts.push({ t: Math.round(e.startTime), value: e.value, sources: (e.sources || []).map(s => {
          const n = s.node && s.node.nodeType === 3 ? s.node.parentElement : s.node, R = r => [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)];
          return { path: n && n.isConnected && window.__um ? __um.path(n) : null, label: n && window.__um ? __um.label(n) : "(removed)", text: n && window.__um ? __um.txt(n).slice(0, 40) : "", from: R(s.previousRect), to: R(s.currentRect) };
        }) });
      }
    }).observe({ type: "layout-shift", buffered: true });
  } catch {}
};

async function loadOnce(browser, url, dev, opts, ctx) {
  const o = { hide: opts.hide, lazy: false, settleMs: 0, init: RECORD, ctx,
    beforeGoto: async (page, c) => {
      const cdp = await c.newCDPSession(page);
      await cdp.send("Network.enable");
      if (/^https?:/.test(url)) await cdp.send("Network.emulateNetworkConditions", SLOW_4G);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    } };
  const t0 = Date.now();
  const { ctx: c, page, log } = await openPage(browser, url, dev, o);
  // wait until nothing has moved for a while
  let last = -1, still = 0;
  while (Date.now() - t0 < opts.maxMs) {
    const n = await page.evaluate(() => window.__umShifts.length).catch(() => last);
    if (n === last) { still += 250; if (still >= opts.quietMs) break; } else { last = n; still = 0; }
    await page.waitForTimeout(250);
  }
  const shifts = await page.evaluate(() => window.__umShifts).catch(() => []);
  return { ctx:c,page,log,shifts, ms: Date.now() - t0 };
}

// what moved most in one load: one line per element, biggest first
function movers(shifts) {
  const m = new Map();
  for (const s of shifts) for (const src of s.sources) {
    const k = src.label + "|" + (src.path || "");
    const dy = src.to[1] - src.from[1], dx = src.to[0] - src.from[0], dh = src.to[3] - src.from[3];
    if (!m.has(k)) m.set(k, { ...src, score: 0, at: s.t, moves: [] });
    const x = m.get(k); x.score += s.value / Math.max(1, s.sources.length); x.moves.push({ t: s.t, dx, dy, dh });
  }
  return [...m.values()].sort((a, b) => b.score - a.score);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = args();
  try {
    const url = targetUrl(a._[0]);
    const out=outDir(a.out||"ui-measure-out","shift");
    const devs = (list(a.devices).length ? list(a.devices) : ["iphone", "tablet", "laptop"]).map(device);
    const opts = { hide: list(a.hide), quietMs: +a["quiet-ms"] || 2500, maxMs: +a["max-ms"] || 20000 };
    const browser = await launch();
    const raw = [], loads = [];
    for (const d of devs) {
      const seen = { new: [], returning: [] };
      for (let round = 1; round <= 2; round++) {
        const first = await loadOnce(browser, url, d, opts, null);
        const second = await loadOnce(browser, url, d, opts, first.ctx);   // same profile: a returning visitor
        for (const [visit, r] of [["new", first], ["returning", second]]) {
          const score = r.shifts.reduce((s, x) => s + x.value, 0), all = movers(r.shifts);
          // parts that moved only because a box around them moved are folded into that box: one finding per cause
          const outer = await r.page.evaluate(ps => {
            const els = ps.map(p => { try { return p ? document.querySelector(p) : null; } catch { return null; } });
            const depth = e => { let d = 0; for (; e; e = e.parentElement) d++; return d; };
            return els.map((e, i) => { if (!e) return -1; let best = -1;
              els.forEach((a, j) => { if (j !== i && a && a !== e && a.contains(e) && (best < 0 || depth(a) < depth(els[best]))) best = j; });
              return best; });
          }, all.map(x => x.path)).catch(() => all.map(() => -1));
          all.forEach((x, i) => { if (outer[i] >= 0) all[outer[i]].within = (all[outer[i]].within || 0) + 1; });
          const mv = all.filter((x, i) => outer[i] < 0);
          loads.push({ assetStatus:evidence(r.log), device: d.name, visit, round, score: +score.toFixed(4), ms: r.ms, shifts: r.shifts.length, top: mv.slice(0, 5).map(x => `${x.label} ${x.moves.map(m => `${m.dy ? `down ${m.dy}px` : ""}${m.dx ? ` across ${m.dx}px` : ""}${m.dh ? ` height ${m.dh > 0 ? "+" : ""}${m.dh}px` : ""}`.trim()).join(", ")}`) });
          seen[visit].push(mv);
          for (const [i,x] of mv.entries()) {
            if (!x.path) continue;
            const file=path.join(out,"proof","shift-"+d.name+"-"+visit+"-"+round+"-"+i+".png");
            x.proof=await proofShot(r.page,file,x.path,0).catch(()=>null);
          }
        }
        await first.ctx.close();
      }
      for (const visit of ["new", "returning"]) {
        const [one, two] = seen[visit];
        const onceOnly=two.filter(y=>!one.some(x=>x.label===y.label && x.path===y.path));
        for (const x of [...one,...onceOnly]) {
          const again = !onceOnly.includes(x) && two.find(y=>y.label===x.label && y.path===x.path);
          const both=!!(again && again.proof && x.proof);
          const moves = x.moves.map(m => [m.dy && `${m.dy > 0 ? "down" : "up"} ${Math.abs(m.dy)}px`, m.dx && `${m.dx > 0 ? "right" : "left"} ${Math.abs(m.dx)}px`, m.dh && `${m.dh > 0 ? "taller" : "shorter"} by ${Math.abs(m.dh)}px`].filter(Boolean).join(" and ") + ` at ${(m.t / 1000).toFixed(1)}s`);
          raw.push({ check: "layout-shift", lane: both ? "proven" : "your-call", reproduced:both, rounds:onceOnly.includes(x)?[2]:again?[1,2]:[1], secondProof:again?.proof, path: x.path, label: x.label, text: x.text, where: `${d.name}-${visit}`, key: `layout-shift|${x.label}|${x.path}`,
            detail: `${x.text ? `"${x.text}" ` : x.path ? "" : "a part that was then removed "}moved by itself while the page loaded (${visit} visitor): ${moves.slice(0, 3).join("; ")}${x.within ? `; ${x.within} part(s) inside it moved with it` : ""}; its share of the shift score is ${x.score.toFixed(4)}${again ? "" : " (seen in one of two loads)"}`, proof: x.proof || null, source: "ui-measure" });
        }
      }
    }
    await browser.close();
    const findings = group(raw, "S");
    for (const f of findings) {
      const rows=raw.filter(x=>x.key===f.key);
      f.observations=rows.map(({where,rounds,proof,secondProof})=>({where,rounds,proof,secondProof}));
      f.reproduced=rows.every(x=>x.reproduced);
      f.lane=f.reproduced && f.path?"proven":"your-call";
    }
    save(path.join(out, "shift.json"), { tool: "ui-measure/shift", url, when: new Date().toISOString(), conditions: /^https?:/.test(url) ? "slow 4G, CPU 4x slower" : "CPU 4x slower (a page opened as a file loads without a network, so the network is not slowed)", metric:"Sum of observed movement events, not field CLS",loads, findings });
    console.log(`\n${url}`);
    for (const l of loads.filter(l => l.round === 1)) console.log(`  ${l.device.padEnd(8)} ${l.visit.padEnd(9)} shift score ${l.score}${l.top.length ? `  — ${l.top.slice(0, 2).join(" | ")}` : ""}`);
    const p = findings.filter(f => f.lane === "proven");
    console.log(`proven: ${p.length}  your-call: ${findings.length - p.length}`);
    for (const f of p.slice(0, 20)) console.log(`  ${f.id} ${f.label} @ ${f.at.join(",")} — ${f.details[f.at[0]]}`);
    console.log(`\nfull report: ${path.join(out, "shift.json")}`);
  } catch (e) { console.error(e.message); process.exit(e.code === "NO_PLAYWRIGHT" || e.code === "NO_BROWSER" ? 2 : 1); }
}
