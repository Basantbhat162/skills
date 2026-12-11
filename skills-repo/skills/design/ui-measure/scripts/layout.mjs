#!/usr/bin/env node
// Layout sweep: open the page fresh at each width (and window height) and measure it. Every "proven" finding is then
// measured again on another fresh page; only what shows up twice is marked reproduced.
// Usage: node layout.mjs <url-or-file> --out <dir> [--widths 360,768,1366x657] [--state a.json,b.json] [--hide ".dev-only"]
//        [--breakpoints | --no-breakpoints] [--no-shots]
// Without --widths it tests every common phone, tablet and computer width, short laptop windows, and the edges of the
// page's own breakpoints (999 and 1000 for a 1000px breakpoint).
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";
import { HERE, LAYOUT_WIDTHS, args, list, targetUrl, outDir, save, launch, openPage, widthDevice, sizeDevice, proofShot, group, readStates } from "./lib.mjs";

const AUDIT = fs.readFileSync(path.join(HERE, "vendor", "uiaudit.js"), "utf8");
const POSITION = fs.readFileSync(path.join(HERE, "position.js"), "utf8");
// checks whose details differ per width by a number: one finding per kind of element, with each width's numbers kept
const BY_ELEMENT = new Set(["card-width-jump", "divider-spacing", "line-styles-mixed", "row-lines-split", "heading-gap-grows", "card-off-centre", "row-extra-line", "grid-orphan", "icon-off-centre", "button-inset", "label-wraps", "placeholder-cut", "dividers-misaligned", "sticky-taller-than-window", "jump-lands-under-bar"]);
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

// A sticky or fixed part taller than the window: while it is stuck, its bottom is cut off (a side card whose Pay button
// sits below a short laptop window). Parts that scroll inside themselves are fine. Proven when a control is cut off.
const STICKY_TALL = () => {
  const out = [], H = innerHeight;
  const cands = [...document.querySelectorAll("body *")].filter(e => { const s = getComputedStyle(e); return ((s.position === "sticky" && s.top !== "auto") || s.position === "fixed") && __um.visible(e, s); });
  const scrolls = x => /auto|scroll/.test(getComputedStyle(x).overflowY) && x.scrollHeight > x.clientHeight + 1;
  for (const e of cands.filter(e => !cands.some(o => o !== e && o.contains(e)))) {
    const s = getComputedStyle(e);
    if (__um.isNotice(e)) continue;
    if (scrolls(e) || [...e.querySelectorAll("*")].some(x => scrolls(x) && x.getBoundingClientRect().height >= e.getBoundingClientRect().height * 0.5)) continue;
    let r;
    if (s.position === "sticky") {
      __um.jump(0);
      const topPx = parseFloat(s.top), r0 = e.getBoundingClientRect(), natural = r0.top + scrollY;
      const par = e.parentElement, ps = getComputedStyle(par), pr = par.getBoundingClientRect();
      const end = pr.bottom + scrollY - parseFloat(ps.paddingBottom) - parseFloat(ps.borderBottomWidth) - r0.height - topPx, start = natural - topPx;
      if (end - start < 8) continue;   // it never actually sticks
      __um.jump((start + end) / 2);
      if (!__um.stuck(e)) continue;
      r = e.getBoundingClientRect();
    } else { __um.jump(0); r = e.getBoundingClientRect(); }
    if (r.bottom <= H + 1 || r.top >= H || r.right <= 0 || r.left >= innerWidth) continue;
    const isCtrl = x => /^(A|BUTTON|INPUT|SELECT|TEXTAREA)$/.test(x.tagName) || x.getAttribute("role") === "button";
    const lost = [...e.querySelectorAll("*")].filter(x => __um.visible(x) && x.getBoundingClientRect().bottom > H + 1 && (isCtrl(x) || [...x.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())));
    if (!lost.length) continue;   // only empty space or decoration is cut
    const ctrls = lost.filter(isCtrl);
    out.push({ check: "sticky-taller-than-window", lane: ctrls.length ? "proven" : "your-call", path: __um.path(e), label: __um.label(e), text: __um.txt(e).slice(0, 50), scrollY: Math.round(scrollY),
      detail: `${s.position === "fixed" ? "fixed in place" : "while it is stuck"}, it is ${Math.round(r.height)}px tall but only ${Math.round(H - r.top)}px of the ${H}px window is left below its top: the bottom ${Math.round(r.bottom - H)}px is cut off${ctrls.length ? `, with ${ctrls.slice(0, 3).map(x => `"${(__um.txt(x) || x.tagName.toLowerCase()).slice(0, 25)}"`).join(", ")}` : ""}${s.position === "sticky" ? ", until its section ends" : ""}`,
      nums: { height: Math.round(r.height), window: H, top: Math.round(r.top), cutPx: Math.round(r.bottom - H) } });
  }
  __um.jump(0);
  return out;
};

// In-page links ("46 reviews", "See delivery times"): tap each the way a person would, then see whether the first line
// of what it jumps to lands under a sticky header.
const LINKS = () => {
  const seen = new Set(), out = [];
  for (const a of document.querySelectorAll('a[href^="#"]')) {
    const raw = a.getAttribute("href").slice(1); if (!raw || raw === "top" || seen.has(raw)) continue;
    let id; try { id = decodeURIComponent(raw); } catch { continue; }
    const t = document.getElementById(id) || document.getElementsByName(id)[0];
    if (!t || t === document.body || t.contains(a) || !__um.visible(a) || !__um.visible(t)) continue;
    seen.add(raw); out.push({ link: __um.path(a), id, text: __um.txt(a).slice(0, 40) });
  }
  return out.slice(0, 8);
};
const JUMP = async ({ link, id, text }) => {
  const a = document.querySelector(link); if (!a) return null;
  a.scrollIntoView({ block: "center", behavior: "instant" });
  await new Promise(r => setTimeout(r, 120));
  a.click();   // the link's own behaviour: the browser's jump, or the page's script
  await new Promise(r => setTimeout(r, 150)); await __um.waitScroll(); await new Promise(r => setTimeout(r, 250)); await __um.waitScroll();
  const t = document.getElementById(id) || document.getElementsByName(id)[0];
  if (!t || !__um.visible(t)) return null;
  // the first thing a person looks for there: the first line of words, or a picture
  let q = null, words = "";
  const rg = document.createRange(), tw = document.createTreeWalker(t, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = tw.nextNode(); n && !q; n = tw.nextNode()) {
    if (n.nodeType === 3) { if (!n.textContent.trim() || !n.parentElement || !__um.visible(n.parentElement)) continue; rg.selectNodeContents(n); const r = [...rg.getClientRects()].find(x => x.width > 0.5 && x.height > 0.5); if (r) { q = r; words = n.textContent.trim().replace(/\s+/g, " "); } }
    else if (/^(IMG|svg|VIDEO|PICTURE)$/.test(n.tagName) && __um.visible(n)) { const r = n.getBoundingClientRect(); if (r.height > 8) { q = r; words = n.alt || "a picture"; } }
  }
  if (!q) { const tr = t.getBoundingClientRect(); q = tr; words = __um.txt(t); }
  if (q.bottom <= 0 || q.top >= innerHeight) return null;   // the link did not bring it into view: not a jump to judge
  const heads = __um.bars().filter(b => !b.contains(t) && !t.contains(b) && !__um.isNotice(b)).map(b => [b, b.getBoundingClientRect()])
    .filter(([, r]) => r.top <= 2 && r.bottom < innerHeight * 0.5 && r.width >= innerWidth * 0.5);
  for (const [hd, hr] of heads) {
    const over = hr.bottom - q.top;
    if (over < Math.max(4, q.height * 0.3) || q.right <= hr.left || q.left >= hr.right) continue;
    const x = Math.min(Math.max(q.left + Math.min(q.width, 40) / 2, hr.left + 1), hr.right - 1), hit = document.elementFromPoint(x, Math.max(q.top + 2, 1));
    if (!hit || !hd.contains(hit)) continue;
    return { check: "jump-lands-under-bar", path: __um.path(t), label: __um.label(t), text: words.slice(0, 50), scrollY: Math.round(scrollY),
      detail: `the link "${text}" jumps to ${__um.label(t)}, but its first line ("${words.slice(0, 30)}") lands ${Math.round(Math.min(over, q.height))}px under ${__um.label(hd)}, which is ${Math.round(hr.bottom)}px tall${over >= q.height ? ": completely hidden" : ""}`,
      nums: { headerBottom: Math.round(hr.bottom), lineTop: Math.round(q.top), hiddenPx: Math.round(Math.min(over, q.height)) } };
  }
  return null;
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
  const raw = []; let heads = [];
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
    for (const fn of [PAGE_ENDS, BAR_CLASH, STICKY_UNDER, STICKY_TALL, EDGE_MISMATCH, NOTICES]) for (const f of await page.evaluate(fn)) raw.push({ lane: "proven", ...f, source: "ui-measure" });
    await page.evaluate(() => __um.jump(0));
    const pos = await page.evaluate(POSITION);
    for (const f of pos.findings) raw.push({ ...f, source: "ui-measure" });
    heads = pos.heads || [];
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
    // last, because a tap can change the page: in-page links that land under a sticky header
    if (!opts.noJumps) for (const j of await page.evaluate(LINKS).catch(() => [])) {
      const f = await page.evaluate(JUMP, j).catch(() => null); if (!f) continue;
      raw.push({ lane: "proven", ...f, source: "ui-measure" });
      const want = opts.proveKeys?.find(([k]) => k === `${f.check}|${f.path}`);
      if (want) await proofShot(page, want[1], f.path, f.scrollY);
    }
  } finally { await ctx.close(); }
  return { raw: raw.map(f => ({ ...f, where: dev.name, key: `${f.check}|${f.path}` })), log, heads };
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

// ---------- a heading much farther from its text on a computer than on a phone ----------
// A gap fixed at one size only (a phone-only rule) shows up as the same heading floating far above its words on a
// computer. Compared per state: the phone size nearest 390 against the computer size nearest 1366.
function headingGaps(heads) {
  const out = [], byState = new Map();
  for (const v of heads.values()) { if (!byState.has(v.state)) byState.set(v.state, []); byState.get(v.state).push(v); }
  for (const runs of byState.values()) {
    const near = (lo, hi, aim) => runs.filter(v => v.dev.w >= lo && v.dev.w <= hi).sort((a, b) => Math.abs(a.dev.w - aim) - Math.abs(b.dev.w - aim) || b.dev.h - a.dev.h)[0];
    const ph = near(320, 480, 390), pc = near(1000, 1600, 1366); if (!ph || !pc) continue;
    for (const c of pc.list) {
      const p = ph.list.find(x => x.path === c.path); if (!p || p.gap < 0 || c.gap < 0) continue;
      if (c.gap >= p.gap + 12 && c.gap >= 1.6 * Math.max(p.gap, 1) && c.gap / c.fs >= 1.4 * (Math.max(p.gap, 1) / p.fs))
        out.push({ check: "heading-gap-grows", lane: "your-call", path: c.path, label: c.label, text: c.text, where: pc.dev.name, key: `heading-gap-grows|${c.path}`, source: "ui-measure",
          detail: `"${c.text}" sits ${c.gap}px above its text at ${pc.dev.w}px wide but ${p.gap}px at ${ph.dev.w}px: the space grows ${(c.gap / Math.max(p.gap, 1)).toFixed(1)} times while the heading grows ${(c.fs / p.fs).toFixed(1)} times (a spacing fix made for phones only?)`,
          nums: { computerGap: c.gap, phoneGap: p.gap } });
    }
  }
  return out;
}

// ---------- the page's own breakpoints ----------
// Read the widths in its @media rules (also from stylesheets the page cannot read itself: a file on disk, or one GET),
// and test each side of the most used ones, where layouts change and break.
async function breakpoints(browser, url, hide) {
  const { ctx, page } = await openPage(browser, url, widthDevice(1366), { hide });
  const conds = [];
  try {
    const got = await page.evaluate(() => {
      const conds = [], hrefs = [];
      const walk = rules => { for (const r of rules) {
        if (r.media?.mediaText) conds.push(r.media.mediaText);
        if (r.styleSheet) { try { walk(r.styleSheet.cssRules); } catch { if (r.styleSheet.href) hrefs.push(r.styleSheet.href); } }
        if (r.cssRules) { try { walk(r.cssRules); } catch {} }
      } };
      for (const sh of document.styleSheets) { if (sh.media?.mediaText) conds.push(sh.media.mediaText); try { walk(sh.cssRules); } catch { if (sh.href) hrefs.push(sh.href); } }
      return { conds, hrefs: [...new Set(hrefs)] };
    });
    conds.push(...got.conds);
    for (const h of got.hrefs.slice(0, 25)) {
      let text = null;
      if (h.startsWith("file:")) { try { text = fs.readFileSync(fileURLToPath(h), "utf8"); } catch {} }
      else if (/^https?:/.test(h)) { const res = await page.request.get(h, { timeout: 8000 }).catch(() => null); if (res?.ok()) text = await res.text().catch(() => null); await res?.dispose().catch(() => {}); }
      if (text) for (const m of text.matchAll(/@media([^{;]+)\{/g)) conds.push(m[1]);
    }
  } finally { await ctx.close(); }
  const uses = new Map(), edge = new Map();
  const note = (b, pair) => { if (b < 320 || b > 1920) return; uses.set(b, (uses.get(b) || 0) + 1); edge.set(b, pair); };
  const toPx = (v, u) => +v * (u === "px" ? 1 : 16);
  for (const c of conds) {
    for (const m of c.matchAll(/(min|max)-width\s*:\s*([\d.]+)(px|em|rem)/g)) { const v = toPx(m[2], m[3]); if (m[1] === "min") { const b = Math.ceil(v); note(b, [b - 1, b]); } else { const b = Math.floor(v); note(b + 1, [b, b + 1]); } }
    for (const m of c.matchAll(/width\s*(>=|>|<=|<)\s*([\d.]+)(px|em|rem)/g)) { const v = toPx(m[2], m[3]); const b = m[1] === ">=" || m[1] === "<" ? Math.ceil(v) : Math.floor(v) + 1; note(b, [b - 1, b]); }
  }
  const top = [...uses].sort((x, y) => y[1] - x[1]).slice(0, 5).map(([b]) => b).sort((x, y) => x - y);
  return { found: top, widths: [...new Set(top.flatMap(b => edge.get(b)))].filter(w => w >= 320 && w <= 1920) };
}

// ---------- command line ----------
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = args();
  try {
    const url = targetUrl(a._[0]);
    const out = outDir(a.out || "ui-measure-out", /^L\d+-.+\.png$/);
    const shotsDir = a["no-shots"] ? null : path.join(out, "shots"); if (shotsDir) fs.mkdirSync(shotsDir, { recursive: true });
    const given = list(a.widths).filter(Boolean);
    const hide = list(a.hide), states = readStates(a.state);
    const browser = await launch();
    let sizes = given.length ? given : LAYOUT_WIDTHS;
    if (a.breakpoints || (!given.length && !a["no-breakpoints"])) {
      const bp = await breakpoints(browser, url, hide);
      const extra = bp.widths.filter(w => !sizes.map(String).includes(String(w)));
      if (bp.found.length) console.log(`the page's breakpoints: ${bp.found.join(", ")}px${extra.length ? `; adding widths ${extra.join(", ")}` : ""}`);
      sizes = [...sizes, ...extra];
    }
    const devs = [...new Map(sizes.map(sizeDevice).map(d => [d.name, d])).values()].sort((x, y) => x.w - y.w || x.h - y.h);
    // every state is measured at every size; a run is one size in one state
    const runs = states.flatMap(st => devs.map(d => ({ dev: { ...d, name: d.name + (st.name ? "@" + st.name : "") }, state: st })));
    const opts = { hide, shotsDir, dark: !!a.dark };
    const raw = [], logs = [], heads = new Map();
    for (const run of runs) {
      const r = await layoutAt(browser, url, run.dev, { ...opts, state: run.state.steps });
      raw.push(...r.raw); logs.push(r.log); heads.set(run.dev.name, { dev: run.dev, state: run.state.name, list: r.heads });
      console.log(`${run.dev.name}: ${r.raw.filter(f => f.lane === "proven").length} proven-candidates, ${r.raw.filter(f => f.lane === "your-call").length} your-call`);
    }
    raw.push(...headingGaps(heads));
    // "your call" items repeat per element (every price label at 11px): one finding per kind of element and value
    const plain = l => String(l).replace(/:nth-(of-type|child)\(\d+\)/g, "");
    for (const f of raw) {
      if (BY_ELEMENT.has(f.check)) f.key = `${f.check}|${f.lane === "proven" ? f.path : plain(f.label)}`;
      else if (f.lane !== "proven") f.key = `${f.check}|${plain(f.label)}|${f.check === "notice-covers-screen" ? "" : String(f.detail).replace(/ at \d+px wide/, "")}`;
    }
    const counted = new Map(); for (const f of raw) if (f.lane !== "proven") counted.set(f.key, (counted.get(f.key) || new Set()).add(f.path));
    const findings = group([...raw, ...assetFindings(logs, url)], "L");
    for (const f of findings) if (counted.has(f.key)) f.count = counted.get(f.key).size;
    // measure every proven finding again on a fresh page, at the first size it showed up, and save a proof screenshot;
    // the position checks of the "your call" lane get the same, for the first 12 of them, so each has a screenshot too
    const byRun = new Map();
    const want = [...findings.filter(f => f.lane === "proven" && f.where !== "all"), ...findings.filter(f => f.lane === "your-call" && BY_ELEMENT.has(f.check)).slice(0, 12)];
    for (const f of want) { const w = f.at[0]; if (!byRun.has(w)) byRun.set(w, []); byRun.get(w).push(f); }
    for (const [w, fs_] of byRun) {
      const run = runs.find(x => x.dev.name === w);
      const shot = f => path.join(out, "proof", `${f.id}-${w}.png`);
      const again = await layoutAt(browser, url, run.dev, { ...opts, state: run.state.steps, shotsDir: null, proveKeys: fs_.map(f => [`${f.check}|${f.path}`, shot(f)]) });
      for (const f of fs_) {
        const same = again.raw.filter(x => x.check === f.check && (x.path === f.path || (f.lane !== "proven" && BY_ELEMENT.has(f.check) && plain(x.label) === plain(f.label))));
        f.reproduced = same.length > 0; f.proof = same.some(x => x.path === f.path) ? shot(f) : null;
      }
    }
    // a missing file counts as reproduced when more than one fresh page load asked for it
    for (const f of findings) if (f.where === "all" && f.lane === "proven" && f.url) f.reproduced = logs.filter(l => [...l.httpErrors, ...l.aborted].some(e => e.url === f.url)).length >= 2;
    await browser.close();
    const report = { tool: "ui-measure/layout", url, when: new Date().toISOString(), browser: browser.__channel, sizes: devs.map(d => `${d.w}x${d.h}`), states: states.map(st => st.name || "as loaded"), hidden: hide, findings };
    save(path.join(out, "layout.json"), report);
    const p = findings.filter(f => f.lane === "proven");
    console.log(`\n${url}\nproven-candidates: ${p.length} (${p.filter(f => f.reproduced).length} reproduced on a fresh page)  your-call: ${findings.filter(f => f.lane === "your-call").length}  info: ${findings.filter(f => f.lane === "info").length}`);
    for (const f of p.slice(0, 30)) console.log(`  ${f.id} ${f.reproduced ? "✓" : "✗"} ${f.check.padEnd(20)} ${f.label}\n       @ ${f.at.length === runs.length ? "all sizes" : f.at.join(",")} — ${f.details[f.at[0]]}`);
    console.log(`\nfull report: ${path.join(out, "layout.json")}`);
  } catch (e) { console.error(e.message); process.exit(e.code === "NO_PLAYWRIGHT" || e.code === "NO_BROWSER" ? 2 : 1); }
}
