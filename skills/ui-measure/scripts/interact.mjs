#!/usr/bin/env node
// Use the page like a person: tap every in-page control and press Tab through the page, at phone, tablet and computer sizes.
// Finds controls hidden under something, taps that change nothing, keyboard focus that lands out of sight, and layers
// (search screens, menus) left open on top of the page. Every suspect is tried again alone on a fresh page; only what
// fails twice is reported. No data is sent: requests other than GET are blocked and counted as "tried to send".
// Usage: node interact.mjs <url-or-file> --out <dir> [--devices phone,tablet,laptop] [--state steps.json] [--hide sel]
//        [--max 80] [--no-taps] [--no-tab] [--tab-phones]
import path from "node:path";
import { pathToFileURL } from "node:url";
import { DEFAULT_DEVICES, args, list, targetUrl, outDir, save, launch, openPage, device, alive, tap, proofShot, group, readSteps, requireDemo, evidence } from "./lib.mjs";

// visible controls, in page order, tagged so they can be found again
const CANDIDATES = max => {
  const sel = "a[href], button, input:not([type=hidden]), select, textarea, summary, label, [role=button], [role=link], [role=tab], [role=checkbox], [role=radio], [role=switch], [onclick], [tabindex='0']";
  const seen = new Set(), out = [];
  for (const e of document.querySelectorAll(sel)) {
    // Inventory all candidates before applying any owner-specified limit.
    const c = e.tagName === "LABEL" ? (e.control ? e : null) : e;
    if (!c || seen.has(c)) continue; seen.add(c);
    if (e.tagName === "LABEL" && e.control && seen.has(e.control)) continue;
    const s = getComputedStyle(c), r = c.getBoundingClientRect();
    if (c.disabled || c.getAttribute("aria-disabled") === "true" || c.closest("[aria-hidden=true], [inert], details:not([open]) > :not(summary)") || !__um.visible(c, s) || r.width < 8 || r.height < 8) continue;
    if (s.pointerEvents === "none") continue;   // cannot be tapped by design (keyboard-only menu buttons, disabled looks)
    if (r.right <= 0 || r.left >= innerWidth) continue;   // parked off-canvas on purpose
    if (/skip|sr-only|screen-reader/i.test(c.className)) continue;
    if (e.control && e.tagName !== "LABEL") seen.add(e.control);
    const href = c.getAttribute("href");
    const navigates = c.tagName === "A" && href && !href.startsWith("#") && !/^javascript:/i.test(href);
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(c.tagName) && !/^(checkbox|radio|button|submit|reset|image)$/i.test(c.type || "");
    const submits = (c.tagName === "BUTTON" && (c.type || "submit") === "submit" && c.form) || (c.tagName === "INPUT" && /submit|image/.test(c.type));
    // tabindex="0" alone makes a box reachable by keyboard (a scrollable table, a region); it is not a promise that a tap does something
    const readOnly = c.matches("[tabindex='0']") && !c.matches("a[href], button, input, select, textarea, summary, label, [role=button], [role=link], [role=tab], [role=checkbox], [role=radio], [role=switch], [role=menuitem], [onclick]");
    c.setAttribute("data-um", out.length);
    const selected = ["aria-selected", "aria-pressed", "aria-checked"].some(a => c.getAttribute(a) === "true") || (c.getAttribute("aria-current") || "false") !== "false";
    out.push({ i: out.length, path: __um.path(c), label: __um.label(c), text: __um.txt(c), tappable: !navigates && !typing && !submits && !readOnly, kind: navigates ? "link" : typing ? "field" : submits ? "submit" : "control",
      risky: /^(pay(?:\s|$)|place order|confirm order|submit|delete|purchase|log ?out|sign ?out|send|unsubscribe|remove account)/i.test(__um.txt(c)) || c.matches("label") && c.control?.type==="submit",
      selected, keyboardOut: c.getAttribute("tabindex") === "-1" });
  }
  return out;
};

// one control: hidden under something? and if it is safe to tap, does tapping change anything?
async function tryOne(page, dev, log, i) {
  const pos = await page.evaluate(i => {
    const e = document.querySelector(`[data-um="${i}"]`); if (!e) return null;
    // a control in a fixed bar (back to top, menu) is tested half-way down the page, where people use it
    let inBar = false; for (let a = e; a && a !== document.body; a = a.parentElement) if (/fixed|sticky/.test(getComputedStyle(a).position)) inBar = true;
    if (inBar) __um.jump(Math.round(__um.maxY() / 2)); else e.scrollIntoView({ block: "center", behavior: "instant" });
    const r = __um.mainRect(e), x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (y < 0 || y >= innerHeight || x < 0 || x >= innerWidth) return { x, y, off: true };
    const t = document.elementFromPoint(x, y), ok = __um.sameTarget(e, t);
    // under a cookie banner or other dismissible notice: not a bug of the control; the notice is reported by layout.mjs
    if (!ok && t && [...__um.bars(), ...__um.layers()].some(b => b.contains(t) && __um.isNotice(b))) return { x, y, off: true };
    return { x, y, ok, top: t ? __um.label(t) : null, topPath: t ? __um.path(t) : null };
  }, i);
  if (!pos) return { gone: true };
  if (pos.off) return { off: true };
  if (!pos.ok) return { covered: pos.top, coveredPath: pos.topPath, x: pos.x, y: pos.y };
  return pos;
}
async function tapOne(page, dev, log, i, pos, wait=700) {
  await page.evaluate(i => {
    window.__umMut = 0; window.__umMo?.disconnect();
    window.__umMo = new MutationObserver(ms => { window.__umMut += ms.filter(m => !(m.type === "attributes" && /^data-um/.test(m.attributeName))).length; });
    window.__umMo.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });
    const e = document.querySelector(`[data-um="${i}"]`);
    document.querySelectorAll("[data-um-tapped]").forEach(x => x.removeAttribute("data-um-tapped")); e?.setAttribute("data-um-tapped", "");
    window.__umB = { rendered:document.body.innerText, state:e?.outerHTML?.match(/aria-(selected|checked|pressed|expanded)="[^"]*"/g)?.join("|"), y: scrollY, x: scrollX, act: document.activeElement, url: location.href,
      checked: [...document.querySelectorAll("input:checked, [aria-checked=true], [aria-pressed=true], [aria-selected=true], [aria-expanded=true]")].length,
      motion: (document.getAnimations?.() || []).filter(x => x.playState === "running").length + "|" + [...document.querySelectorAll("video, audio")].map(m => m.paused).join(","),
      layers: [...document.querySelectorAll("body *")].filter(l => { const s = getComputedStyle(l); return /fixed|absolute/.test(s.position) && __um.visible(l, s); }).length };
  }, i);
  await page.waitForTimeout(300);
  const noise = await page.evaluate(() => { const n = window.__umMut; window.__umMut = 0; return n; });
  const before = { nav: log.navigations.length, blocked: log.blocked.length, popups: log.popups };
  // Playwright's own tap/click: it maps page coordinates to the screen correctly even when a phone browser has zoomed out
  const loc = page.locator(`[data-um="${i}"]`);
  try { await (dev.mobile ? loc.tap({timeout:2500}) : loc.click({timeout:2500})); }
  catch { return {changed:false,skipped:"not actionable"}; }
  await page.waitForTimeout(wait);
  if (!(await alive(page)) || log.navigations.length > before.nav) return { changed: true, how: "navigates" };
  const a = await page.evaluate(() => { const b = window.__umB; window.__umMo.disconnect();
    const self = document.querySelector("[data-um-tapped]"), act = document.activeElement;
    return { textChanged:document.body.innerText!==b.rendered, controlChanged:self?.outerHTML?.match(/aria-(selected|checked|pressed|expanded)="[^"]*"/g)?.join("|")!==b.state, mut: window.__umMut, dy: Math.round(scrollY - b.y), dx: Math.round(scrollX - b.x), url: location.href !== b.url,
      focus: act !== b.act && act !== document.body && !(self && (act === self || self.contains(act))),   // a tapped button taking focus itself is not an effect
      checked: [...document.querySelectorAll("input:checked, [aria-checked=true], [aria-pressed=true], [aria-selected=true], [aria-expanded=true]")].length !== b.checked,
      // pausing or playing an animation or a video changes nothing in the page's HTML
      motion: (document.getAnimations?.() || []).filter(x => x.playState === "running").length + "|" + [...document.querySelectorAll("video, audio")].map(m => m.paused).join(",") !== b.motion,
      layers: [...document.querySelectorAll("body *")].filter(l => { const s = getComputedStyle(l); return /fixed|absolute/.test(s.position) && __um.visible(l, s); }).length !== b.layers }; });
  const how = a.url ? "changes the address" : log.blocked.length > before.blocked ? "tries to send data (blocked by the test)" : log.popups > before.popups ? "opens a new tab"
    : a.checked ? "changes a selection" : a.motion ? "pauses or plays motion" : Math.abs(a.dy) > 2 || Math.abs(a.dx) > 2 ? "scrolls the page" : a.layers ? "opens or closes a layer"
    : a.controlChanged ? "control state" : a.textChanged ? "visible text" : a.focus ? "moves focus" : null;
  return { changed: !!how, how, ...a, noise };
}
async function tapsAt(browser, url, dev, opts, out) {
  let { ctx, page, log } = await openPage(browser, url, dev, opts);
  const all = await page.evaluate(CANDIDATES, opts.max);
  const cands = all.slice(0, opts.max);
  const observations = [], assetStatus=evidence(log);
  let tapped=0;
  const suspects = [], works = { navigates: 0, other: 0 };
  let layersAtStart = await page.evaluate(() => __um.layers().length);
  for (const c of cands) {
    const trace={path:c.path,kind:c.kind,outcome:"not attempted"};
    observations.push(trace);
    const identity=await page.evaluate(i=>__um.path(document.querySelector('[data-um="'+i+'"]')),c.i);
    if(identity!==c.path) {trace.outcome="target changed"; continue;}
    const pos = await tryOne(page, dev, log, c.i);
    if (pos.gone || pos.off) {trace.outcome=pos.gone?"missing":"outside usable area";continue;}
    if (pos.covered) { trace.outcome="covered";suspects.push({ c, kind: "covered", first: pos }); continue; }
    if (!c.tappable || c.risky) {trace.outcome=c.risky?"sensitive action skipped":"geometry only";continue;}
    const r = await tapOne(page, dev, log, c.i, pos);
    if(r.skipped){trace.outcome=r.skipped;continue;}
    tapped++;
    trace.outcome=r.how || (c.selected?"already selected":"no immediate response");
    if (!r.changed && c.selected) works.alreadySelected = (works.alreadySelected || 0) + 1;   // a tab or filter already chosen: nothing to change
    else if (!r.changed) suspects.push({ c, kind: "no-effect", first: r });
    else if (r.how === "navigates") works.navigates++; else works.other++;
    // anything left open or a page that moved on would spoil the next test: start again from a fresh page
    await page.keyboard.press("Escape").catch(() => {});
    const dirty = !!r.skipped || !(await alive(page)) || r.how === "navigates" || r.how === "changes the address" || r.how === "opens or closes a layer" || (await page.evaluate(() => __um.layers().length).catch(() => 99)) > layersAtStart;
    if (dirty) { await ctx.close(); ({ ctx, page, log } = await openPage(browser, url, dev, opts)); await page.evaluate(CANDIDATES, opts.max); layersAtStart = await page.evaluate(() => __um.layers().length); }
  }
  await ctx.close();
  // every suspect again, alone, on a fresh page
  const confirmed = [], unresolved=[];
  for (const s of suspects) {
    ({ ctx, page, log } = await openPage(browser, url, dev, opts));
    await page.evaluate(CANDIDATES, opts.max);
    const same = await page.evaluate(i => __um.path(document.querySelector(`[data-um="${i}"]`)), s.c.i).catch(() => null);
    if (same !== s.c.path) {unresolved.push({path:s.c.path,reason:"identity changed"});await ctx.close();continue;}
    const pos = await tryOne(page, dev, log, s.c.i);
    let again = null;
    if (s.kind === "covered" && pos.covered) again = { detail: `the middle of "${s.c.text.slice(0, 40)}" is under ${pos.covered}; a tap there hits that instead`, coveredBy: pos.covered };
    if (s.kind === "no-effect" && pos.ok) {
      const r = await tapOne(page, dev, log, s.c.i, pos,opts.retryMs);
      if (!r.skipped && !r.changed) again = { detail: "No visible response within 700 ms or on a fresh attempt within "+opts.retryMs+" ms. Check intended outcome." };
      else unresolved.push({path:s.c.path,reason:r.skipped||"response on longer retry",effect:r.how});
    }
    if (!again && !unresolved.some(x=>x.path===s.c.path)) unresolved.push({path:s.c.path,reason:"did not repeat"});
    if (again) {
      const file = path.join(out, "proof", `tap-${s.kind}-${dev.name}-${s.c.i}.png`);
      await proofShot(page, file, s.c.path);
      // a control taken out of the keyboard order (tabindex -1) that does nothing is often part of a product picture: the owner's call
      const pic = s.kind === "no-effect" && s.c.keyboardOut;
      confirmed.push({ check: s.kind === "covered" ? "control-covered" : "tap-does-nothing", lane: pic ? "your-call" : "proven", path: s.c.path, label: s.c.label, text: s.c.text, where: dev.name,
        detail: again.detail + (pic ? "; it is also out of the keyboard order (tabindex -1), so it may be part of a picture of a product" : ""), proof: file, reproduced: true });
    }
    await ctx.close();
  }
  return { inventory:all.length, tried:cands.length, tapped, skipped:cands.length-tapped,
    remaining:all.length-cands.length, works, suspects:suspects.length, observations, unresolved, assetStatus, confirmed };
}

// what a keyboard user sees at the focused control. again=true looks at the same stop a second time.
const LOOK = again => {
  const e = document.activeElement; if (!e || e === document.body || e === document.documentElement) return null;
  if (!again) { if (e.dataset.umTab) return { repeat: true }; e.dataset.umTab = "1"; }
  const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return { tiny: true, path: __um.path(e) };
  const layers = __um.layers();
  const m = __um.mainRect(e);   // the same point the cover test aims at (the bigger line of a link that wraps)
  const hit = __um.asSeen(e, () => document.elementFromPoint(Math.min(Math.max(m.left + m.width / 2, 0), innerWidth - 1), Math.min(Math.max(m.top + m.height / 2, 0), innerHeight - 1)));
  let coverLayer = layers.find(l => !l.contains(e) && !e.contains(l) && hit && l.contains(hit));
  const cover = __um.cover(e), coverEl = cover.byPath && document.querySelector(cover.byPath);
  // a dismissible notice (cookie banner, promo) on top of focus: the visitor can close it, so it is the owner's call
  const notice = (coverLayer && __um.isNotice(coverLayer) && coverLayer) || (cover.share >= 0.6 && coverEl && [...__um.bars(), ...layers].find(b => b.contains(coverEl) && __um.isNotice(b))) || null;
  if (notice) coverLayer = null;
  return { path: __um.path(e), label: __um.label(e), text: __um.txt(e), cover, layer: coverLayer ? { path: __um.path(coverLayer), label: __um.label(coverLayer) } : null,
    notice: notice ? { path: __um.path(notice), label: __um.label(notice), text: __um.txt(notice).slice(0, 50) } : null,
    // inside something that keeps moving (a marquee, an auto-playing carousel): where it is depends on the moment
    sideways: (r.right <= 0 || r.left >= innerWidth) && r.bottom > 0 && r.top < innerHeight,   // beside the screen: an item of a carousel or marquee
    moving: (() => { for (let a = e; a && a !== document.body; a = a.parentElement) for (const an of a.getAnimations?.() || []) if (an.playState === "running" && !Number.isFinite(an.effect?.getComputedTiming?.().endTime)) return true; return false; })(),
    layersHere: layers.map(l => __um.path(l)), scrollY: Math.round(scrollY) };
};

// Tab through the page like a keyboard user. After each press, wait for smooth scrolling to stop, then check the focused control.
async function walk(browser, url, dev, opts, out, prove) {
  const { ctx, page } = await openPage(browser, url, dev, opts);
  await page.evaluate(() => { __um.jump(0); document.activeElement?.blur?.(); });
  let end="limit";
  const stops = [], labels = [], problems = []; const opened = new Map(), shot = new Map();
  try {
    for (let n = 0; n < (opts.maxTab || 250); n++) {
      await page.keyboard.press("Tab");
      await page.waitForTimeout(60);
      await page.evaluate(() => __um.waitScroll()).catch(() => {});
      if (!(await alive(page))) {end="page unavailable";break;}
      let st = await page.evaluate(LOOK, false);
      if (st && !st.repeat && !st.tiny && (st.layer || st.cover.share >= 0.6)) {
        // menus, skip links and search screens often fade or slide when focus arrives or leaves: let that finish, then look again
        await page.evaluate(() => __um.waitAnims(1200)).catch(() => {}); await page.waitForTimeout(120);
        const again = await page.evaluate(LOOK, true).catch(() => null);
        if (again && again.path === st.path) st = again;
      }
      if (!st) continue; if (st.repeat) {end="focus repeated";break;} if (st.tiny) continue;
      stops.push(st.path); labels.push(`"${st.text.slice(0, 30)}" (${st.label.split(" > ").pop()})`);
      for (const l of st.layersHere) if (!opened.has(l)) opened.set(l, stops.length - 1);   // the stop at which each layer appeared
      if (st.layer) {
        const openedAt = opened.get(st.layer.path), earlier = openedAt !== undefined && openedAt < stops.length - 1 ? labels[openedAt] : null;
        problems.push({ check: "layer-left-open", key: `layer-left-open|${st.layer.path}`, path: st.layer.path, label: st.layer.label, text: st.text, stop: stops.length, scrollY: st.scrollY,
          detail: `keyboard focus moved on to "${st.text.slice(0, 40)}" (${st.label}) but ${st.layer.label} stays open on top of it${earlier ? `; it opened when focus reached ${earlier}` : ""}`, focusPath: st.path });
      } else if (st.notice) {
        problems.push({ check: "focus-under-notice", lane: "your-call", key: `focus-under-notice|${st.notice.path}`, path: st.notice.path, label: st.notice.label, text: st.notice.text, stop: stops.length, scrollY: st.scrollY,
          detail: `until it is dismissed, ${st.notice.label} ("${st.notice.text.slice(0, 30)}") hides keyboard focus, first at "${st.text.slice(0, 30)}" (${st.label.split(" > ").pop()})`, focusPath: st.path });
      } else if (st.cover.share >= 0.6 && (st.moving || st.sideways || await page.evaluate(async () => { const e = document.activeElement, a = e.getBoundingClientRect(); await new Promise(r => setTimeout(r, 400)); const b = e.getBoundingClientRect(); return Math.abs(a.left - b.left) + Math.abs(a.top - b.top) > 2; }).catch(() => false))) {
        problems.push({ check: "focus-in-moving-content", lane: "your-call", key: `focus-in-moving-content|${st.path.replace(/:nth-child\(\d+\)/g, "")}`, path: st.path, label: st.label, text: st.text, stop: stops.length, scrollY: st.scrollY,
          detail: `Tab reaches "${st.text.slice(0, 40)}" inside a strip that moves or scrolls sideways (a marquee or carousel), and it is ${st.cover.by === "off-screen" ? "off the screen" : `under ${st.cover.by}`} at that moment` });
      } else if (st.cover.share >= 0.6) {
        problems.push({ check: "focus-hidden", key: `focus-hidden|${st.path}`, path: st.path, label: st.label, text: st.text, stop: stops.length, scrollY: st.scrollY,
          detail: `after Tab, "${st.text.slice(0, 40)}" has focus but ${st.cover.by === "off-screen" ? "is off the screen" : `is under ${st.cover.by}`}` });
      }
      const f = problems.at(-1);
      if (prove && f && f.stop === stops.length && prove.has(f.key) && !shot.has(f.key)) {
        f.proof = path.join(out, "proof", `tab-${f.check}-${dev.name}-${f.stop}.png`); shot.set(f.key, f.proof);
        await page.screenshot({ path: f.proof });
      }
    }
  } finally { await ctx.close(); }
  for (const p of problems) if (shot.has(p.key)) p.proof = shot.get(p.key);
  return { stops: stops.length, paths:stops, end, problems };
}
async function tabAt(browser, url, dev, opts, out) {
  const first = await walk(browser, url, dev, opts, out, null);
  // one finding per layer (it stays open for every stop after it)
  const uniq = new Map(); for (const p of first.problems) if (!uniq.has(p.key)) uniq.set(p.key, { ...p, count: first.problems.filter(q => q.key === p.key).length });
  if (!uniq.size) return { stops:first.stops, paths:first.paths, end:first.end, confirmed:[], unresolved:[] };
  const second = await walk(browser, url, dev, opts, out, new Set(uniq.keys()));
  const again = new Map(second.problems.map(p => [p.key, p]));
  const confirmed = [...uniq.values()].filter(p => again.has(p.key)).map(p => ({ ...p, lane: p.lane || "proven", where: dev.name, reproduced: true, proof: again.get(p.key).proof || null,
    detail: p.check === "layer-left-open" ? `${p.detail} (${p.count} later Tab stops are hidden behind it)` : p.check === "focus-under-notice" ? `${p.detail}; ${p.count} Tab stops in all` : p.detail }));
  return {stops:first.stops,paths:first.paths,end:first.end,confirmed,unresolved:[...uniq.values()].filter(p=>!again.has(p.key))};
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = args();
  try {
    const url = targetUrl(a._[0]);
    requireDemo(url);
    const out = outDir(a.out || "ui-measure-out","interact");
    const devs = (list(a.devices).length ? list(a.devices) : DEFAULT_DEVICES).map(device);
    const opts = { out,hide:list(a.hide),state:readSteps(a.state),max:+(a.max || Number.MAX_SAFE_INTEGER),maxTab:+(a["max-tab"]||250),retryMs:Math.max(2000,+(a["retry-ms"]||2500)) };
    if (![opts.max,opts.maxTab,opts.retryMs].every(n=>Number.isSafeInteger(n)&&n>0)) throw Error("Invalid interaction limit");
    const browser = await launch();
    const raw = [], perDevice = {};
    for (const d of devs) {
      const res = {};
      try {
        if (!a["no-taps"]) {
          const {confirmed,...details}=await tapsAt(browser,url,d,opts,out);
          res.taps={...details,confirmed:confirmed.length};
          raw.push(...confirmed);
        }
        if (!a["no-tab"] && (!d.mobile || d.w>=600 || a["tab-phones"])) {
          const {confirmed,...details}=await tabAt(browser,url,d,opts,out);
          res.tab={...details,confirmed:confirmed.length};
          raw.push(...confirmed);
        }
      } catch(e) {
        res.blocked={reason:e.message,steps:e.steps,proof:e.proof};process.exitCode=3;
      }
      perDevice[d.name]=res;
      console.log(d.name, res.blocked?.reason || {tapped:res.taps?.tapped,remaining:res.taps?.remaining,stops:res.tab?.stops});
    }
    await browser.close();
    const findings = group(raw.map(f => ({ ...f, key: f.key || `${f.check}|${f.path}` })), "I");
    for (const f of findings) { const r = raw.filter(x => (x.key || `${x.check}|${x.path}`) === f.key); f.proofs = Object.fromEntries(r.map(x => [x.where, x.proof])); f.proof = r[0].proof; }
    save(path.join(out, "interact.json"), { tool: "ui-measure/interact", url, when: new Date().toISOString(), browser: browser.__channel, devices: devs, perDevice, state:a.state?path.basename(a.state):null, hidden: opts.hide, findings });
    console.log(`\n${url}\nconfirmed twice: ${findings.length}`);
    for (const f of findings) console.log(`  ${f.id} ${f.check.padEnd(18)} ${f.label}\n       @ ${f.at.join(",")} — ${f.details[f.at[0]]}`);
    console.log(`\nfull report: ${path.join(out, "interact.json")}`);
  } catch (e) { console.error(e.message); process.exit(e.code === "NO_PLAYWRIGHT" || e.code === "NO_BROWSER" ? 2 : 1); }
}
