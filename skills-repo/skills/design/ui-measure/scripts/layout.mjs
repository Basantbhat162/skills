#!/usr/bin/env node
// Layout sweep: open the page fresh at each width and measure it. Every "proven" finding is then measured again
// on another fresh page; only what shows up twice is marked reproduced.
// Usage: node layout.mjs <url-or-file> --out <dir> [--widths 360,768,1366] [--state steps.json] [--hide ".dev-only"] [--no-shots]
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { HERE, LAYOUT_WIDTHS, args, list, targetUrl, outDir, save, launch, openPage, widthDevice, proofShot, group, readSteps } from "./lib.mjs";

const AUDIT = fs.readFileSync(path.join(HERE, "vendor", "uiaudit.js"), "utf8");
const LANE = {
  "page-overflow-x": "proven", "element-off-viewport": "proven", "text-clipped": "proven", "text-clipped-vertically": "your-call",   // excerpts and "read more" boxes cut text on purpose
  "text-overlap": "proven", "text-spills-box": "proven", "control-spills-card": "proven", "image-distorted": "proven",
  "text-invisible": "proven", "scroll-hidden-content": "proven", "misaligned": "your-call", "text-too-small": "your-call",
  "tap-target-small": "your-call", "text-ellipsized": "info", "decor-off-viewport": "info", "image-distorted-slightly": "your-call",
};

// ---------- checks that run inside the page ----------
// Content that no scroll position can ever show: under a bottom bar at the page end, or under a top bar at the page start.
// One finding per bar, listing what it hides. Dismissible notices (cookie banners) are reported separately as "your call".
const PAGE_ENDS = () => {
  const out = [], H = innerHeight;
  for (const [where, y] of [["page start", 0], ["page end", 1e9]]) {
    const at = __um.jump(y);
    const B = __um.bars();
    const edge = B.filter(b => !__um.isNotice(b)).filter(b => { const r = b.getBoundingClientRect(); return where === "page end" ? r.bottom >= H - 2 && r.top > H * 0.4 : r.top <= 2 && r.bottom < H * 0.6; });
    if (!edge.length) continue;
    const hidden = new Map();
    for (const e of document.querySelectorAll("body *")) {
      if (B.some(b => b.contains(e)) || !__um.visible(e)) continue;
      if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1) && !/^(BUTTON|A|INPUT|IMG|SELECT|TEXTAREA)$/.test(e.tagName)) continue;
      const r = e.getBoundingClientRect(); if (r.bottom <= 0 || r.top >= H) continue;
      const c = __um.cover(e, true);
      const bar = c.share >= 0.6 && c.by !== "off-screen" && edge.find(b => __um.path(b) === c.byPath);
      if (bar) { if (!hidden.has(bar)) hidden.set(bar, []); if (!hidden.get(bar).some(x => x.contains(e) || e.contains(x))) hidden.get(bar).push(e); }
    }
    for (const [bar, els] of hidden) out.push({ check: "hidden-under-bar", path: __um.path(bar), label: __um.label(bar), text: els.map(__um.txt).filter(Boolean).slice(0, 3).join(" | "), scrollY: at,
      detail: `at the ${where}, ${__um.label(bar)} hides ${els.length} item(s) that no scroll position shows: ${els.slice(0, 4).map(e => `"${(__um.txt(e) || e.tagName.toLowerCase()).slice(0, 30)}"`).join(", ")}`,
      hiddenPaths: els.map(__um.path) });
  }
  __um.jump(0);
  return out;
};

// Dismissible notices (cookie banners, promos): how much of the screen they cover until closed. Your call.
const NOTICES = () => {
  __um.jump(0);
  return __um.bars().filter(__um.isNotice).map(b => { const r = b.getBoundingClientRect();
    return { check: "notice-covers-screen", lane: "your-call", path: __um.path(b), label: __um.label(b), text: __um.txt(b).slice(0, 50),
      detail: `${__um.label(b)} covers ${Math.round(100 * (Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)) * (Math.min(r.right, innerWidth) - Math.max(r.left, 0)) / (innerWidth * innerHeight))}% of the screen until it is dismissed` }; });
};

// Two bars on top of each other (a buy bar over the bottom menu, a back-to-top button over a bar). Sampled down the page.
// A sticky element stuck at the top is left to STICKY_UNDER, which knows when that is by design.
const BAR_CLASH = () => {
  const out = new Map(), H = innerHeight, maxY = __um.maxY();
  const topStuck = e => getComputedStyle(e).position === "sticky" && getComputedStyle(e).top !== "auto" && __um.stuck(e);
  for (let y = 0; y <= maxY + H * 0.4; y += Math.round(H * 0.4)) {
    const at = __um.jump(Math.min(y, maxY));
    const B = __um.bars(), R = B.map(b => b.getBoundingClientRect());
    for (let i = 0; i < B.length; i++) for (let j = i + 1; j < B.length; j++) {
      if (topStuck(B[i]) || topStuck(B[j]) || __um.isNotice(B[i]) || __um.isNotice(B[j])) continue;
      const a = R[i], b = R[j], x = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (x <= 4 || h <= 4) continue;
      const [top, under] = (() => { const t = document.elementFromPoint(Math.max(a.left, b.left) + x / 2, Math.max(a.top, b.top) + h / 2); return t && B[j].contains(t) ? [B[j], B[i]] : [B[i], B[j]]; })();
      const k = __um.path(under) + "|" + __um.path(top);
      if (!out.has(k)) out.set(k, { check: "bars-overlap", path: __um.path(under), label: __um.label(under), text: __um.txt(under), scrollY: at,
        detail: `${__um.label(top)} sits on top of ${__um.label(under)}, ${Math.round(x)}×${Math.round(h)} px` });
    }
  }
  __um.jump(0);
  return [...out.values()];
};

// A sticky panel that sticks higher than the bottom of a sticky/fixed header: while stuck, its top is hidden.
// Only reported when the panel would fit below the header (a panel taller than the window slides under it by design).
const STICKY_UNDER = () => {
  const out = [], H = innerHeight;
  const sticky = [...document.querySelectorAll("body *")].filter(e => { const s = getComputedStyle(e); return s.position === "sticky" && s.top !== "auto" && __um.visible(e, s); });
  for (const s of sticky) {
    const st = getComputedStyle(s), topPx = parseFloat(st.top);
    __um.jump(0);
    const r0 = s.getBoundingClientRect(), natural = r0.top + scrollY;
    const par = s.parentElement, ps = getComputedStyle(par), pr = par.getBoundingClientRect();
    const end = pr.bottom + scrollY - parseFloat(ps.paddingBottom) - parseFloat(ps.borderBottomWidth) - r0.height - topPx;
    const start = natural - topPx;
    if (end - start < 8) continue;   // it never actually sticks
    let found = null;
    for (const y of [start + 4, (start + end) / 2, end - 4]) {
      __um.jump(y);
      if (!__um.stuck(s)) continue;
      const sr = s.getBoundingClientRect();
      const heads = __um.bars().filter(b => b !== s && !b.contains(s) && !s.contains(b)).filter(b => { const q = b.getBoundingClientRect(); return q.top <= 2 && q.width >= innerWidth * 0.5 && q.bottom < H * 0.5; });
      for (const hd of heads) {
        const hr = hd.getBoundingClientRect(), oy = hr.bottom - sr.top, ox = Math.min(hr.right, sr.right) - Math.max(hr.left, sr.left);
        if (oy <= 2 || ox <= 4) continue;
        let above = 0;
        for (const fx of [0.2, 0.5, 0.8]) { const t = document.elementFromPoint(Math.max(sr.left, hr.left) + ox * fx, sr.top + Math.min(oy, sr.height) / 2); if (t && hd.contains(t)) above++; }
        if (above < 2) continue;
        if (sr.height > H - hr.bottom) continue;   // too tall to fit below the header: sliding under it is by design
        const hidden = [...s.querySelectorAll("*")].filter(e => { const q = e.getBoundingClientRect(); return q.height > 4 && q.top < hr.bottom - 2 && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()); }).map(__um.txt).filter(Boolean).slice(0, 4);
        found = { check: "sticky-under-header", path: __um.path(s), label: __um.label(s), text: __um.txt(s).slice(0, 50), scrollY: Math.round(scrollY),
          detail: `sticks at top ${Math.round(topPx)}px but ${__um.label(hd)} is ${Math.round(hr.bottom)}px tall and on top: ${Math.round(oy)}px hidden${hidden.length ? ` (${hidden.map(t => `"${t.slice(0, 30)}"`).join(", ")})` : ""}`,
          nums: { stickyTop: Math.round(topPx), headerBottom: Math.round(hr.bottom), hiddenPx: Math.round(oy) } };
        break;
      }
      if (found) break;
    }
    if (found) out.push(found);
  }
  __um.jump(0);
  return out;
};

// In a stacked column, a box that stops short of the shared right edge while its siblings reach it
// (a filter row 620px wide above 720px of cards). Only boxes with a visible edge (background, border, shadow) count.
const EDGE_MISMATCH = () => {
  const out = [];
  const drawsBox = el => { const c = []; let e = el, r0 = el.getBoundingClientRect();
    for (let d = 0; e && d < 3; d++) { c.push(e); const kids = [...e.children].filter(k => { const q = k.getBoundingClientRect(); return Math.abs(q.left - r0.left) < 3 && Math.abs(q.right - r0.right) < 3; }); e = kids.length === 1 ? kids[0] : null; }
    return c.some(x => { const s = getComputedStyle(x); const bg = s.backgroundColor.match(/[\d.]+/g); return (bg && (bg.length < 4 || +bg[3] > 0.05) && s.backgroundColor !== "rgba(0, 0, 0, 0)") || s.backgroundImage !== "none" || s.boxShadow !== "none"
      || ["Top", "Right", "Bottom", "Left"].some(k => parseFloat(s[`border${k}Width`]) > 0 && s[`border${k}Style`] !== "none"); }); };
  for (const p of document.querySelectorAll("body *")) {
    if (p.children.length < 3) continue;
    const ps = getComputedStyle(p); if (!__um.visible(p, ps)) continue;
    if ((/flex/.test(ps.display) && ps.flexDirection.startsWith("row")) || (/grid/.test(ps.display) && ps.gridTemplateColumns.trim().split(/\s+/).length > 1)) continue;
    const pr = p.getBoundingClientRect();
    const cl = pr.left + parseFloat(ps.borderLeftWidth) + parseFloat(ps.paddingLeft), cr = pr.right - parseFloat(ps.borderRightWidth) - parseFloat(ps.paddingRight), cw = cr - cl;
    if (cw < 240) continue;
    const kids = [...p.children].filter(k => { const s = getComputedStyle(k); return !/absolute|fixed|sticky/.test(s.position) && s.float === "none" && !/^inline/.test(s.display) && __um.visible(k, s); });
    if (kids.length < 3) continue;
    const R = kids.map(k => k.getBoundingClientRect());
    const wide = R.map((r, i) => i).filter(i => R[i].width >= cw * 0.5);
    const reach = wide.filter(i => Math.abs(R[i].right - cr) <= 2 && Math.abs(R[i].left - cl) <= 2);
    if (reach.length < 2) continue;
    for (const i of wide) {
      const r = R[i], short = cr - r.right;
      // only the confusing case: almost the full width (70–97%), sharing the left edge
      if (short <= 16 || r.width < cw * 0.7 || r.width > cw * 0.97 || Math.abs(r.left - cl) > 2) continue;
      if (!drawsBox(kids[i])) continue;
      out.push({ check: "edge-mismatch", lane: "your-call", path: __um.path(kids[i]), label: __um.label(kids[i]), text: __um.txt(kids[i]).slice(0, 50),
        detail: `ends at ${Math.round(r.right)}px; ${reach.length} sibling boxes reach ${Math.round(cr)}px (${Math.round(short)}px short)`,
        nums: { right: Math.round(r.right), siblingsRight: Math.round(cr), shortPx: Math.round(short), maxWidth: getComputedStyle(kids[i]).maxWidth } });
    }
  }
  return out;
};

const askedAgain = new Set();
// ---------- one width, fresh page ----------
export async function layoutAt(browser, url, dev, opts = {}) {
  const { ctx, page, log } = await openPage(browser, url, dev, opts);
  const raw = [];
  try {
    // a page wider than the phone: the browser zooms out to fit it, and everything looks smaller
    const zoom = await page.evaluate(w => ({ inner: innerWidth, scroll: document.documentElement.scrollWidth, w }), dev.w);
    if (zoom.inner > dev.w + 1) raw.push({ check: "page-wider-than-screen", lane: "proven", path: "body", label: "page", source: "ui-measure",
      detail: `the page is ${zoom.scroll}px wide on a ${dev.w}px screen; a phone zooms out to fit it, shrinking everything to ${Math.round(100 * dev.w / zoom.inner)}%` });
    await page.evaluate(w => { window.__uiauditW = w; }, dev.w);
    // measure twice, a second apart: anything that moved in between (a slide-in, a carousel, an animation) is not a layout bug
    const pb1 = await page.evaluate(AUDIT);
    await page.waitForTimeout(1000); await page.evaluate(() => __um.waitAnims()).catch(() => {});
    const pb = await page.evaluate(AUDIT);
    const steady = new Set(pb1.findings.map(f => `${f.check}|${f.path}`));
    const keep = pb.findings.filter(f => LANE[f.check] !== "proven" || steady.has(`${f.check}|${f.path}`));
    // a part further down may still be waiting for its scroll-in animation: bring each suspect into view and measure again
    const pending = new Map(keep.filter(f => LANE[f.check] === "proven" && f.path !== "body").map(f => [`${f.check}|${f.path}`, f]));
    const gone = new Set();
    for (let runs = 0; pending.size && runs < 12; runs++) {
      const [k0, f0] = pending.entries().next().value;
      await page.evaluate(p => document.querySelector(p)?.scrollIntoView({ block: "center", behavior: "instant" }), f0.path).catch(() => {});
      await page.waitForTimeout(600); await page.evaluate(() => __um.waitAnims()).catch(() => {});
      const inView = new Set(await page.evaluate(ps => ps.filter(p => { const e = document.querySelector(p); if (!e) return false; const r = e.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; }), [...pending.values()].map(f => f.path)));
      const now = new Set((await page.evaluate(AUDIT)).findings.map(f => `${f.check}|${f.path}`));
      for (const [k, f] of [...pending]) if (k === k0 || inView.has(f.path)) { pending.delete(k); if (!now.has(k)) gone.add(k); }
    }
    await page.evaluate(() => __um.jump(0));
    for (const f of keep) if (!gone.has(`${f.check}|${f.path}`))
      raw.push({ check: f.check, lane: LANE[f.check] || "your-call", path: f.path, label: f.sel, detail: f.detail, source: "pushbuild" });
    for (const fn of [PAGE_ENDS, BAR_CLASH, STICKY_UNDER, EDGE_MISMATCH, NOTICES]) for (const f of await page.evaluate(fn)) raw.push({ lane: "proven", ...f, source: "ui-measure" });
    if (opts.shotsDir) {
      await page.evaluate(() => __um.jump(0));
      await page.screenshot({ path: path.join(opts.shotsDir, `${dev.name}-top.png`) });
      const h = await page.evaluate(() => document.documentElement.scrollHeight);
      await page.screenshot({ path: path.join(opts.shotsDir, `${dev.name}-full.png`), fullPage: h <= 9000, clip: h > 9000 ? { x: 0, y: 0, width: dev.w, height: 9000 } : undefined }).catch(() => {});
    }
    // files the page asked for and then gave up on: ask once more (GET), so a missing file is not hidden by the abort
    for (const a of log.aborted.filter(a => !askedAgain.has(a.url)).slice(0, 25)) {
      askedAgain.add(a.url);
      const res = await page.request.get(a.url, { timeout: 8000, maxRedirects: 5 }).catch(() => null);
      if (res && res.status() >= 400) log.httpErrors.push({ type: a.type, status: res.status(), url: a.url, askedAgain: true, guarded: !!res.headers()["cf-mitigated"] });
      await res?.dispose().catch(() => {});
    }
    if (opts.proveKeys) {   // re-check run: make proof screenshots for the findings asked about
      for (const [key, file] of opts.proveKeys) {
        const f = raw.find(x => `${x.check}|${x.path}` === key);
        if (f) await proofShot(page, file, f.path, f.scrollY);
      }
    }
  } finally { await ctx.close(); }
  return { raw: raw.map(f => ({ ...f, where: dev.name, key: `${f.check}|${f.path}` })), log };
}

function assetFindings(logs, pageUrl) {
  const out = [], seen = new Set();
  // a page opened as a file: "/x.js" (a path from the site root) points at the root of the drive and only works on the server
  const fromRoot = u => { try {
    if (!pageUrl.startsWith("file:") || !u.startsWith("file:")) return false;
    const seg = x => decodeURIComponent(new URL(x).pathname).split("/").filter(Boolean).slice(0, 2).join("/");
    return seg(u) !== seg(pageUrl);   // outside the page's own top folder: a site-root path like /cdn-cgi/...
  } catch { return false; } };
  for (const log of logs) {
    for (const e of log.httpErrors) { const k = "asset|" + e.url; if (seen.has(k)) continue; seen.add(k);
      // a bot guard (Cloudflare) answering the second request proves nothing about the file
      const sure = !e.guarded && (!e.askedAgain || e.status === 404 || e.status === 410);
      out.push({ check: "asset-missing", lane: sure ? "proven" : "your-call", key: k, url: e.url, label: e.url.split("?")[0].split("/").slice(-2).join("/"),
        detail: `${e.type} returns HTTP ${e.status}: ${e.url}${e.askedAgain ? " (the page requests it, then gives up on it; asked again with one GET)" : ""}`, where: "all", source: "network" }); }
    for (const e of log.failed) { const k = "failed|" + e.url; if (seen.has(k)) continue; seen.add(k);
      const demo = e.crossOriginFromFile || fromRoot(e.url);
      out.push({ check: demo ? "asset-blocked-in-file-demo" : "asset-failed", lane: demo ? "info" : "your-call", key: k,
        label: e.url.split("?")[0].split("/").slice(-2).join("/"), detail: `${e.type} failed (${e.error}): ${e.url}${demo ? " — only because the page was opened as a file; check it on the live site" : ""}`, where: "all", source: "network" }); }
    for (const m of log.pageErrors) { const k = "js|" + m; if (seen.has(k)) continue; seen.add(k);
      out.push({ check: "js-error", lane: "info", key: k, label: "page script", detail: m, where: "all", source: "console" }); }
  }
  return out;
}

// ---------- command line ----------
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = args();
  try {
    const url = targetUrl(a._[0]);
    const out = outDir(a.out || "ui-measure-out", /^L\d+-w\d+\.png$/);
    const shotsDir = a["no-shots"] ? null : path.join(out, "shots"); if (shotsDir) fs.mkdirSync(shotsDir, { recursive: true });
    const widths = list(a.widths).map(Number).filter(Boolean);
    const devs = (widths.length ? widths : LAYOUT_WIDTHS).map(widthDevice);
    const opts = { hide: list(a.hide), state: readSteps(a.state), shotsDir, dark: !!a.dark };
    const browser = await launch();
    const raw = [], logs = [];
    for (const d of devs) {
      const r = await layoutAt(browser, url, d, opts);
      raw.push(...r.raw); logs.push(r.log);
      console.log(`${d.name}: ${r.raw.filter(f => f.lane === "proven").length} proven-candidates, ${r.raw.filter(f => f.lane === "your-call").length} your-call`);
    }
    // "your call" items repeat per element (every price label at 11px): one finding per kind of element and value
    for (const f of raw) if (f.lane !== "proven") { f.key = `${f.check}|${String(f.label).replace(/:nth-(of-type|child)\(\d+\)/g, "")}|${f.check === "notice-covers-screen" ? "" : String(f.detail).replace(/ at \d+px wide/, "")}`; }
    const counted = new Map(); for (const f of raw) if (f.lane !== "proven") counted.set(f.key, (counted.get(f.key) || new Set()).add(f.path));
    const findings = group([...raw, ...assetFindings(logs, url)], "L");
    for (const f of findings) if (counted.has(f.key)) f.count = counted.get(f.key).size;
    // measure every proven finding again on a fresh page, at the first width it showed up, and save a proof screenshot
    const byWidth = new Map();
    for (const f of findings) if (f.lane === "proven" && f.where !== "all") { const w = f.at[0]; if (!byWidth.has(w)) byWidth.set(w, []); byWidth.get(w).push(f); }
    for (const [w, fs_] of byWidth) {
      const d = devs.find(x => x.name === w);
      const proveKeys = fs_.map(f => [f.key, path.join(out, "proof", `${f.id}-${w}.png`)]);
      const again = await layoutAt(browser, url, d, { ...opts, shotsDir: null, proveKeys });
      const keys = new Set(again.raw.map(f => f.key));
      for (const f of fs_) { f.reproduced = keys.has(f.key); f.proof = f.reproduced ? path.join(out, "proof", `${f.id}-${w}.png`) : null; }
    }
    // a missing file counts as reproduced when more than one fresh page load asked for it
    for (const f of findings) if (f.where === "all" && f.lane === "proven" && f.url) f.reproduced = logs.filter(l => [...l.httpErrors, ...l.aborted].some(e => e.url === f.url)).length >= 2;
    await browser.close();
    const report = { tool: "ui-measure/layout", url, when: new Date().toISOString(), browser: browser.__channel, widths: devs.map(d => d.w), state: opts.state, hidden: opts.hide, findings };
    save(path.join(out, "layout.json"), report);
    const p = findings.filter(f => f.lane === "proven");
    console.log(`\n${url}\nproven-candidates: ${p.length} (${p.filter(f => f.reproduced).length} reproduced on a fresh page)  your-call: ${findings.filter(f => f.lane === "your-call").length}  info: ${findings.filter(f => f.lane === "info").length}`);
    for (const f of p.slice(0, 30)) console.log(`  ${f.id} ${f.reproduced ? "✓" : "✗"} ${f.check.padEnd(20)} ${f.label}\n       @ ${f.at.length === devs.length ? "all widths" : f.at.join(",")} — ${f.details[f.at[0]]}`);
    console.log(`\nfull report: ${path.join(out, "layout.json")}`);
  } catch (e) { console.error(e.message); process.exit(e.code === "NO_PLAYWRIGHT" || e.code === "NO_BROWSER" ? 2 : 1); }
}
