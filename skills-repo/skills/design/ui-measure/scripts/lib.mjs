// Shared code for the ui-measure scripts. Find-only: pages are opened in a real browser, never changed on disk,
// and no data is sent: every request that is not a GET is blocked, and the page is kept from navigating away.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { pathToFileURL, fileURLToPath } from "node:url";

export const HERE = path.dirname(fileURLToPath(import.meta.url));
export const CACHE = process.env.UI_MEASURE_HOME || path.join(os.homedir(), ".cache", "ui-measure");

// ---------- devices ----------
// phones, tablets and computers, plus short laptop windows (1366 wide with the browser's bars taking 111 or 0 px)
export const LAYOUT_WIDTHS = [320, 360, 375, 390, 412, 430, 600, 768, 820, 1000, 1024, 1200, 1366, 1440, 1920, "1366x657", "1366x768"];
export const DEVICES = {
  "phone-small": { w: 320, h: 568, mobile: true },
  "phone": { w: 360, h: 740, mobile: true },
  "iphone": { w: 390, h: 844, mobile: true },
  "phone-large": { w: 430, h: 932, mobile: true },
  "tablet": { w: 768, h: 1024, mobile: true },
  "tablet-wide": { w: 1024, h: 768, mobile: true },
  "laptop": { w: 1366, h: 657, mobile: false },
  "desktop": { w: 1920, h: 1080, mobile: false },
};
export const DEFAULT_DEVICES = ["phone", "iphone", "tablet", "laptop", "desktop"];
export function widthDevice(w) {
  return { name: `w${w}`, w, h: w <= 600 ? 800 : w <= 1024 ? 1024 : 900, mobile: w < 1024 };
}
// a layout size: a width (its usual height), or WIDTHxHEIGHT for a window of that height
export function sizeDevice(x) { return /^\d+x\d+m?$/.test(String(x)) ? device(String(x)) : widthDevice(+x); }
export function device(name) {
  if (DEVICES[name]) return { name, ...DEVICES[name] };
  const m = /^(\d+)x(\d+)(m?)$/.exec(name);   // "412x915m" = custom size, m = mobile (touch)
  if (m) return { name, w: +m[1], h: +m[2], mobile: m[3] === "m" || +m[1] < 1024 };
  throw new Error(`Unknown device "${name}". Use one of ${Object.keys(DEVICES).join(", ")} or WIDTHxHEIGHT (add m for touch).`);
}

// ---------- arguments ----------
export function args(argv = process.argv.slice(2)) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith("--")) { out._.push(a); continue; }
    const k = a.slice(2), v = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : true;
    if (k in out) out[k] = [].concat(out[k], v); else out[k] = v;
  }
  return out;
}
export const list = v => v === undefined ? [] : [].concat(v).flatMap(x => String(x).split(",")).map(s => s.trim()).filter(Boolean);
export function targetUrl(t) {
  if (!t) throw new Error("Give a URL (https://...) or a path to an .html file.");
  if (/^(https?|file):/i.test(t)) return t;
  const p = path.resolve(t);
  if (!fs.existsSync(p)) throw new Error(`File not found: ${p}`);
  return pathToFileURL(p).href;
}
// make <dir>/proof. mine: the names of this script's own screenshots; those left from an earlier run are removed,
// so a folder used twice never shows an old screenshot next to the new report. Other files are never touched.
export function outDir(dir, mine) {
  const p = path.join(dir, "proof"); fs.mkdirSync(p, { recursive: true });
  if (mine) for (const f of fs.readdirSync(p)) if (mine.test(f)) fs.rmSync(path.join(p, f), { force: true });
  return dir;
}
export const save = (file, data) => fs.writeFileSync(file, JSON.stringify(data, null, 1));
export const slug = s => String(s).replace(/[^a-z0-9]+/gi, "-").replace(/^-|-$/g, "").slice(0, 60).toLowerCase();

// ---------- browser ----------
export async function loadPlaywright() {
  const bases = [path.join(process.cwd(), "x.js"), path.join(CACHE, "x.js"), fileURLToPath(import.meta.url)];
  for (const base of bases) for (const name of ["playwright", "playwright-core"]) {
    try {
      const file = createRequire(base).resolve(name);
      const m = await import(pathToFileURL(file).href);
      const pw = m.chromium ? m : m.default;
      if (pw?.chromium) return { pw, from: file };
    } catch { /* try the next place */ }
  }
  const err = new Error(`Playwright is not installed. Run once:\n  npm install --prefix "${CACHE}" playwright-core\nthen run this command again.`);
  err.code = "NO_PLAYWRIGHT"; throw err;
}
export async function launch() {
  const { pw } = await loadPlaywright();
  const tries = [{ channel: "chrome" }, { channel: "msedge" }, {}];
  const errors = [];
  for (const t of tries) {
    try { const b = await pw.chromium.launch({ headless: true, ...t }); b.__channel = t.channel || "playwright-chromium"; return b; }
    catch (e) { errors.push(`${t.channel || "chromium"}: ${e.message.split("\n")[0]}`); }
  }
  const err = new Error(`No browser found (tried Chrome, Edge, Playwright Chromium).\nInstall Chrome, or run:\n  npx --prefix "${CACHE}" playwright-core install chromium\n${errors.join("\n")}`);
  err.code = "NO_BROWSER"; throw err;
}

// ---------- in-page helpers (installed in every document) ----------
export const HELPERS = () => {
  if (window.__um) return;
  const um = window.__um = {};
  um.path = el => {
    if (!el || !el.tagName) return null;
    if (el === document.body) return "body";
    const parts = [];
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      if (e === document.body) { parts.unshift("body"); break; }
      if (e.id && document.querySelectorAll("#" + CSS.escape(e.id)).length === 1) { parts.unshift("#" + CSS.escape(e.id)); break; }
      const i = e.parentElement ? [...e.parentElement.children].indexOf(e) + 1 : 1;
      parts.unshift(e.tagName.toLowerCase() + ":nth-child(" + i + ")");
    }
    return parts.join(" > ");
  };
  um.label = el => {
    if (!el || !el.tagName) return String(el);
    const p = [];
    for (let e = el; e && e !== document.body && p.length < 3; e = e.parentElement) {
      let s = e.tagName.toLowerCase();
      if (e.id) { p.unshift(s + "#" + e.id); break; }
      const c = [...e.classList].filter(x => !/^(css|sc|jsx)-|\d{4,}/.test(x)).slice(0, 2);
      if (c.length) s += "." + c.join(".");
      p.unshift(s);
    }
    return p.join(" > ");
  };
  um.txt = e => (e?.innerText || e?.value || e?.placeholder || e?.getAttribute?.("aria-label") || e?.alt || e?.title || "").trim().replace(/\s+/g, " ").slice(0, 70);
  um.jump = y => { window.scrollTo({ top: y, left: 0, behavior: "instant" }); return Math.round(window.scrollY); };
  um.maxY = () => Math.max(0, document.documentElement.scrollHeight - innerHeight);
  um.visible = (e, s = getComputedStyle(e)) => {
    const r = e.getBoundingClientRect();
    return r.width > 2 && r.height > 2 && s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05
      && e.checkVisibility?.({ checkOpacity: true, checkVisibilityCSS: true }) !== false;
  };
  um.onScreen = r => r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
  um.stuck = (e, s = getComputedStyle(e)) => {   // a sticky element sitting at its sticky offset right now
    if (s.position !== "sticky") return false;
    const r = e.getBoundingClientRect();
    if (s.top !== "auto" && Math.abs(r.top - parseFloat(s.top)) <= 1) return true;
    if (s.bottom !== "auto" && Math.abs(innerHeight - r.bottom - parseFloat(s.bottom)) <= 1) return true;
    return false;
  };
  // fixed elements, and sticky elements that are stuck now; outermost only
  um.bars = () => {
    const all = [...document.querySelectorAll("body *")].filter(e => {
      const s = getComputedStyle(e);
      if (s.position !== "fixed" && s.position !== "sticky") return false;
      if (!um.visible(e, s) || !um.onScreen(e.getBoundingClientRect())) return false;
      return s.position === "fixed" || um.stuck(e, s);
    });
    return all.filter(e => !all.some(o => o !== e && o.contains(e)));
  };
  // a notice the visitor can dismiss: cookie banners, toasts, promo strips with a close button
  um.isNotice = b => {
    const id = (b.id + " " + b.className + " " + (b.getAttribute("aria-label") || "") + " " + (b.getAttribute("role") || "")).toLowerCase();
    if (/cookie|consent|gdpr|notice|toast|notification|alertdialog|promo|announcement/.test(id)) return true;
    return [...b.querySelectorAll("button, [role=button], a")].some(x => /^(accept|reject|agree|allow|deny|decline|got it|ok|okay|close|dismiss|no thanks|i understand|×|✕|x)\b/i.test((x.innerText || x.getAttribute("aria-label") || "").trim()));
  };
  um.clickable = e => e?.closest?.("a[href], button, label, summary, select, textarea, input, [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=radio], [onclick], [tabindex]:not([tabindex='-1'])") || null;
  um.sameTarget = (ctrl, hit) => {
    if (!hit) return false;
    if (ctrl === hit || ctrl.contains(hit) || hit.contains(ctrl)) return true;
    for (const l of ctrl.labels || []) if (l === hit || l.contains(hit)) return true;
    const a = um.clickable(hit), b = um.clickable(ctrl);
    if (a && (a === b || a.contains(ctrl))) return true;
    if (hit.closest("label")?.control === ctrl) return true;
    if (ctrl.tagName === "LABEL" && ctrl.control && (hit === ctrl.control || ctrl.control.contains(hit))) return true;   // a floating label under its own field
    return false;
  };
  // the part of el to aim at: for a link or label that wraps onto two lines, the bigger line, not the middle of both
  um.mainRect = el => { const rs = [...el.getClientRects()].filter(x => x.width > 0 && x.height > 0);
    return rs.length > 1 ? rs.reduce((a, b) => (a.width * a.height >= b.width * b.height ? a : b)) : el.getBoundingClientRect(); };
  // run fn while el answers hit-testing. The question is "can a person see it": an element that ignores the mouse
  // (pointer-events: none, like a menu that opens on keyboard focus) is invisible to hit-testing, so for the
  // measurement only it is made to answer, then put back exactly as it was.
  um.asSeen = (el, fn) => {
    const ghost = getComputedStyle(el).pointerEvents === "none", was = el.style.getPropertyValue("pointer-events"), pri = el.style.getPropertyPriority("pointer-events");
    if (ghost) el.style.setProperty("pointer-events", "auto", "important");
    try { return fn(); }
    finally { if (ghost) { if (was) el.style.setProperty("pointer-events", was, pri); else el.style.removeProperty("pointer-events"); } }
  };
  // share of 5 sample points of el that are hidden under something else, and what that is
  um.cover = (el, onlyBars = false) => um.asSeen(el, () => um.coverNow(el, onlyBars));
  um.coverNow = (el, onlyBars) => {
    const r = um.mainRect(el), B = onlyBars ? um.bars().filter(b => !b.contains(el)) : null;
    let hit = 0, n = 0, by = null, byPath = null;
    for (const [fx, fy] of [[.5, .5], [.2, .3], [.8, .3], [.2, .7], [.8, .7]]) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy; n++;
      if (x < 0 || x >= innerWidth || y < 0 || y >= innerHeight) { hit++; by = by || "off-screen"; continue; }
      const t = document.elementFromPoint(x, y);
      if (!t || um.sameTarget(el, t)) continue;
      if (onlyBars) { const b = B.find(b => b.contains(t)); if (!b) continue; hit++; by = um.label(b); byPath = um.path(b); }
      else { hit++; by = um.label(t); byPath = um.path(t); }
    }
    return { share: hit / n, by, byPath, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] };
  };
  // big layers (search screens, menus, dialogs) covering at least half the screen; outermost only
  um.layers = () => [...document.querySelectorAll("body *")].filter(l => {
    const s = getComputedStyle(l); if (!/fixed|absolute/.test(s.position) || !um.visible(l, s) || s.pointerEvents === "none") return false;
    const r = l.getBoundingClientRect(); const w = Math.min(r.right, innerWidth) - Math.max(r.left, 0), h = Math.min(r.bottom, innerHeight) - Math.max(r.top, 0);
    return w > 0 && h > 0 && w * h >= innerWidth * innerHeight * 0.5;
  }).filter((l, _, all) => !all.some(o => o !== l && o.contains(l)));
  // wait for running animations that end (entrance slides, fades) to finish; endless loops are ignored
  um.waitAnims = (cap = 3000) => {
    const ending = () => (document.getAnimations?.() || []).filter(a => a.playState === "running" && Number.isFinite(a.effect?.getComputedTiming?.().endTime));
    return Promise.race([Promise.all(ending().map(a => a.finished.catch(() => {}))), new Promise(r => setTimeout(r, cap))]);
  };
  um.waitScroll = () => new Promise(res => {   // smooth scrolling: wait until the page stops moving
    let last = scrollY, same = 0, t0 = performance.now();
    const tick = () => { if (Math.abs(scrollY - last) < 0.5) same++; else same = 0; last = scrollY;
      if (same >= 4 || performance.now() - t0 > 2500) return res(Math.round(scrollY)); setTimeout(tick, 50); };
    setTimeout(tick, 50);
  });
};

// ---------- open a page safely ----------
export async function openPage(browser, url, dev, opts = {}) {
  // phones and tablets say so, as real ones do: some sites send a different page to them
  const major = (browser.version?.() || "130").split(".")[0];
  const userAgent = !dev.mobile ? undefined : dev.w < 600
    ? `Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${major}.0.0.0 Mobile Safari/537.36`
    : `Mozilla/5.0 (Linux; Android 14; Pixel Tablet) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${major}.0.0.0 Safari/537.36`;
  // opts.ctx: open another page in the same browser profile (a returning visitor keeps cookies and storage)
  const ctx = opts.ctx || await browser.newContext({
    viewport: { width: dev.w, height: dev.h }, isMobile: !!dev.mobile, hasTouch: !!dev.mobile, userAgent,
    deviceScaleFactor: 1, colorScheme: opts.dark ? "dark" : "light", reducedMotion: opts.reducedMotion ? "reduce" : "no-preference",
  });
  if (!opts.ctx) {
    await ctx.addInitScript(HELPERS);
    // dev-only elements are hidden before the page first draws, so hiding them moves nothing
    if (opts.hide?.length) await ctx.addInitScript(sels => {
      const css = sels.map(x => `${x}{display:none!important}`).join("\n"), put = () => { const st = document.createElement("style"); st.textContent = css; document.documentElement.appendChild(st); };
      if (document.documentElement) put(); else document.addEventListener("readystatechange", put, { once: true });
    }, opts.hide);
    for (const fn of [].concat(opts.init || [])) await ctx.addInitScript(fn);
  }
  const page = await ctx.newPage();
  const log = { blocked: [], navigations: [], failed: [], aborted: [], httpErrors: [], pageErrors: [], popups: 0, t0: Date.now() };
  let loaded = false;
  const origin = /^https?:/.test(url) ? new URL(url).origin : null;
  page.on("pageerror", e => log.pageErrors.push(e.message.split("\n")[0].slice(0, 200)));
  page.on("requestfailed", r => {
    const t = r.failure()?.errorText || "";
    if (/BLOCKED_BY_CLIENT/.test(t)) return;   // stopped by these scripts
    // the page itself gave up on a file (a removed <link>, a lazy image): its answer is unknown, so layout.mjs asks again with one GET
    if (/ERR_ABORTED/.test(t)) { if (/^https?:/.test(r.url()) && /stylesheet|script|font|image/.test(r.resourceType())) log.aborted.push({ type: r.resourceType(), url: r.url().slice(0, 300) }); return; }
    log.failed.push({ type: r.resourceType(), url: r.url().slice(0, 300), error: t, crossOriginFromFile: !origin && /^https?:/.test(r.url()) });
  });
  page.on("response", r => {
    const t = r.request().resourceType();
    if (r.status() >= 400 && /stylesheet|script|font|image|document/.test(t) && !(t === "document" && r.request().frame() === page.mainFrame()))
      log.httpErrors.push({ type: t, status: r.status(), url: r.url().slice(0, 300) });
  });
  page.on("popup", p => { log.popups++; p.close().catch(() => {}); });   // a new tab this page opened
  page.on("dialog", d => d.dismiss().catch(() => {}));
  await page.route("**/*", route => {
    const q = route.request();
    if (q.method() !== "GET" && q.method() !== "HEAD") { log.blocked.push({ at: Date.now(), method: q.method(), url: q.url().slice(0, 200) }); return route.abort("blockedbyclient"); }
    if (loaded && q.isNavigationRequest() && q.frame() === page.mainFrame()) { log.navigations.push({ at: Date.now(), url: q.url().slice(0, 300) }); return route.abort("blockedbyclient"); }
    return route.continue();
  });
  if (opts.beforeGoto) await opts.beforeGoto(page, ctx);
  const resp = await page.goto(url, { waitUntil: "load", timeout: opts.timeout || 90000 });
  if (resp && resp.status() >= 400) log.mainStatus = resp.status();
  loaded = true;
  await settle(page, opts);
  if (opts.hide?.length) await page.evaluate(sels => sels.forEach(s => { try { document.querySelectorAll(s).forEach(e => e.remove()); } catch {} }), opts.hide);
  if (opts.state?.length) { log.state = await runSteps(page, dev, opts.state, { quiet: true }); await settle(page, { ...opts, lazy: false }); }
  return { ctx, page, log };
}

export async function settle(page, opts = {}) {
  await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
  await page.evaluate(async lazy => {
    await document.fonts?.ready;
    if (lazy) { for (let y = 0; y < document.documentElement.scrollHeight; y += Math.round(innerHeight * 0.8)) { __um.jump(y); await new Promise(r => setTimeout(r, 40)); } __um.jump(0); }
    const imgs = [...document.images].filter(i => !i.complete && i.loading !== "lazy");
    await Promise.race([Promise.all(imgs.map(i => new Promise(r => { i.addEventListener("load", r, { once: true }); i.addEventListener("error", r, { once: true }); }))), new Promise(r => setTimeout(r, 5000))]);
    await __um.waitAnims();
  }, opts.lazy !== false).catch(() => {});
  await page.waitForTimeout(opts.settleMs ?? 400);
}

export const alive = page => page.evaluate(() => !!window.__um && document.readyState !== "loading").catch(() => false);

export async function tap(page, dev, x, y) {
  if (dev.mobile) await page.touchscreen.tap(x, y); else await page.mouse.click(x, y);
}

// ---------- steps: reach a state, or run a flow ----------
// A step is one of: {"tap": "<locator>"}, {"fill": "<locator>", "value": "..."}, {"press": "Tab"}, {"scroll": "<locator>"|number},
// {"select": "<locator>", "value": "..."}, {"text": "<locator>", "value": "...", "all": false} (put other words in matching
// elements, in this browser only, to try long or short data), {"wait": ms},
// {"expect": "<locator>", "visible": true|false, "focused": true|false, "label": "..."}.
// Locators are Playwright selectors: "text=Pay", "css=#user_id", "role=button[name=/pay/i]" or plain CSS.
export async function runSteps(page, dev, steps, opts = {}) {
  const results = [];
  for (const [i, step] of steps.entries()) {
    const r = { i: i + 1, step };
    try {
      if (step.tap) {
        const loc = page.locator(step.tap).first();
        await loc.evaluate(e => e.scrollIntoView({ block: "center", behavior: "instant" }));
        await page.waitForTimeout(150);
        // hit-test in page coordinates; when a phone has zoomed out, screen coordinates differ by the zoom
        const p = await loc.evaluate(e => {
          const b = __um.mainRect(e); if (b.width < 1 || b.height < 1) return null;
          const x = b.left + b.width / 2, y = b.top + b.height / 2, t = document.elementFromPoint(x, y), v = window.visualViewport || { offsetLeft: 0, offsetTop: 0, scale: 1 };
          return { hit: t ? __um.label(t) : null, covered: !__um.sameTarget(e, t), sx: (x - v.offsetLeft) * v.scale, sy: (y - v.offsetTop) * v.scale };
        });
        if (!p) throw new Error("not visible");
        r.hit = p.hit; r.coveredAtTap = p.covered;
        // a covered control: tap where a person would and hit the cover; otherwise use Playwright's tap, which maps zoom correctly
        if (r.coveredAtTap) await tap(page, dev, p.sx, p.sy);
        else await (dev.mobile ? loc.tap({ force: true, timeout: 5000 }) : loc.click({ force: true, timeout: 5000 }));
      } else if (step.fill !== undefined) {
        const loc = page.locator(step.fill).first();
        await loc.evaluate(e => e.scrollIntoView({ block: "center", behavior: "instant" }));   // where a person would have it when typing
        await loc.fill(String(step.value ?? ""));
      } else if (step.press) {
        await page.keyboard.press(step.press);
      } else if (step.select !== undefined) {
        await page.locator(step.select).first().selectOption(String(step.value ?? ""));
      } else if (step.text !== undefined) {
        // long names, two-line names, big numbers: change the words on screen (the page's files are not touched)
        const n = await page.locator(step.text).evaluateAll((els, [v, all]) => { (all ? els : els.slice(0, 1)).forEach(e => { e.textContent = v; }); return els.length; }, [String(step.value ?? ""), step.all !== false]);
        if (!n) throw new Error("no element matches");
      } else if (step.scroll !== undefined) {
        if (typeof step.scroll === "number") await page.evaluate(y => __um.jump(y), step.scroll);
        else await page.locator(step.scroll).first().evaluate(e => e.scrollIntoView({ block: "center", behavior: "instant" }));
      } else if (step.wait) {
        await page.waitForTimeout(step.wait);
      }
      if (!step.wait) { await page.waitForTimeout(step.after ?? 600); await page.evaluate(() => __um.waitScroll()).catch(() => {}); }
      if (step.expect) {
        const loc = page.locator(step.expect).first();
        const st = await loc.evaluate(e => ({ visible: __um.visible(e) && __um.onScreen(e.getBoundingClientRect()), cover: __um.cover(e, true), focused: document.activeElement === e || e.contains(document.activeElement) })).catch(() => ({ visible: false, missing: true }));
        r.expect = st;
        r.pass = (step.visible === undefined || (step.visible ? st.visible && (!st.cover || st.cover.share < 0.4) : !st.visible)) && (step.focused === undefined || st.focused === step.focused);
      }
      if (!opts.quiet) {
        r.after = await page.evaluate(() => {
          const a = document.activeElement, has = a && a !== document.body;
          const msgs = [...document.querySelectorAll("[role=alert], [aria-live]:not([aria-live=off]), [aria-invalid=true], .error, .errors, [class*=error-], [class*=-error], [class*=invalid]")]
            .filter(m => __um.visible(m) && __um.txt(m)).slice(0, 5).map(m => ({ label: __um.label(m), text: __um.txt(m), onScreen: __um.onScreen(m.getBoundingClientRect()), cover: __um.cover(m, true).share }));
          return { scrollY: Math.round(scrollY), focused: has ? { label: __um.label(a), text: __um.txt(a), cover: __um.cover(a, true) } : null, messages: msgs };
        });
        if (opts.shotDir) { r.shot = path.join(opts.shotDir, `${opts.prefix || "step"}-${String(i + 1).padStart(2, "0")}.png`); await page.screenshot({ path: r.shot }); }
      }
    } catch (e) { r.error = e.message.split("\n")[0].slice(0, 200); r.pass = false; }
    results.push(r);
  }
  return results;
}
export function readSteps(file) {
  if (!file) return [];
  const j = JSON.parse(fs.readFileSync(file, "utf8"));
  return Array.isArray(j) ? j : j.steps;
}
// --state a.json,b.json (or --state given twice): one state per file, named after the file; none = the page as loaded
export function readStates(arg) {
  const files = list(arg);
  return files.length ? files.map(f => ({ name: path.basename(f, ".json"), steps: readSteps(f) })) : [{ name: null, steps: [] }];
}

// ---------- proof screenshots ----------
export async function proofShot(page, file, cssPath, scrollY) {
  await page.evaluate(([p, y]) => {
    if (typeof y === "number") __um.jump(y);
    const e = p && document.querySelector(p);
    if (e && typeof y !== "number") e.scrollIntoView({ block: "center", behavior: "instant" });
    if (e) { e.__umOutline = [e.style.outline, e.style.outlineOffset]; e.style.outline = "3px solid #ff0040"; e.style.outlineOffset = "2px"; }
  }, [cssPath, scrollY]).catch(() => {});
  await page.waitForTimeout(120);
  await page.screenshot({ path: file });
  await page.evaluate(p => { const e = p && document.querySelector(p); if (e && e.__umOutline) [e.style.outline, e.style.outlineOffset] = e.__umOutline; }, cssPath).catch(() => {});
  return file;
}

// group raw findings (one per width or device) into one finding per problem
export function group(raw, idPrefix) {
  const m = new Map();
  for (const f of raw) {
    const k = f.key || `${f.check}|${f.path || f.label}`;
    if (!m.has(k)) m.set(k, { ...f, key: k, at: [], details: {} });
    const g = m.get(k); g.at.push(f.where); g.details[f.where] = f.detail;
  }
  const order = { proven: 0, "your-call": 1, info: 2 };
  return [...m.values()].sort((a, b) => order[a.lane] - order[b.lane] || b.at.length - a.at.length).map((g, i) => ({ id: `${idPrefix}${i + 1}`, ...g }));
}
