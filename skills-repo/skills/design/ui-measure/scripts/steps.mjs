// Steps are user-authored data. Reject unknown keys before opening a browser.
import fs from "node:fs";
import path from "node:path";

const actions = {
  tap: ["at", "points"], press: [], fill: ["value"], select: ["value"],
  hover: [], scroll: [], text: ["value", "all"], wait: [],
  expect: ["visible", "focused", "value", "exactText", "contains", "checked",
    "expanded", "selected", "disabled", "count", "url", "timeout"],
};
const bool = ["visible", "focused", "checked", "expanded", "selected", "disabled", "all"];
const point = v => typeof v === "number" && v > 0 && v < 1;
const delay = v => Number.isInteger(v) && v >= 0 && v <= 30000;
const owns = (o, k) => Object.hasOwn(o, k);

export function validateSteps(steps, { state = false, flow = false } = {}) {
  if (!Array.isArray(steps) || !steps.length) throw Error("Expected a nonempty steps array.");
  let split = false;
  for (const [i, step] of steps.entries()) {
    const bad = msg => { throw Error("Step " + (i + 1) + ": " + msg); };
    if (!step || typeof step !== "object") bad("expected a step object");
    const keys = Object.keys(step), found = keys.filter(k => owns(actions, k));
    if (found.length !== 1) bad("choose one supported action or expectation");
    const key = found[0], value = step[key];
    for (const k of keys) {
      if (![key, "label", "after", ...actions[key]].includes(k)) bad("unsupported " + k + " for " + key);
      if (bool.includes(k) && typeof step[k] !== "boolean") bad(k + " must be boolean");
      if (["after", "timeout", "wait"].includes(k) && !delay(step[k])) bad("invalid milliseconds");
      if (["exactText", "contains", "url", "label"].includes(k) && typeof step[k] !== "string") bad(k + " must be text");
    }
    if (key !== "wait" && !(key === "scroll" && Number.isFinite(value)) &&
        (typeof value !== "string" || !value.trim())) bad("invalid " + key);
    if (["fill", "select", "text"].includes(key) && !owns(step, "value")) bad("missing value");
    if (owns(step, "value") && !["string", "number"].includes(typeof step.value)) bad("invalid value");
    if (owns(step, "count") && !(Number.isInteger(step.count) && step.count >= 0)) bad("invalid count");
    if (key === "expect" && !actions.expect.some(k => k !== "timeout" && owns(step, k))) bad("no assertion");
    if (owns(step, "at") && !point(step.at)) bad("at must be between 0 and 1");
    if (owns(step, "points")) {
      if (!flow || split || owns(step, "at") || !Array.isArray(step.points) || !step.points.length ||
          step.points.length > 9 || !step.points.every(point) || new Set(step.points).size !== step.points.length)
        bad("use one flow tap with 1-9 distinct vertical points between 0 and 1");
      split = true;
    }
  }
  if ((state || flow) && !steps.at(-1).expect) throw Error("End the state or flow with an observable expect step.");
  return steps;
}

export function readSteps(file, options = {state: true}) {
  if (!file) return [];
  const json = JSON.parse(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
  return validateSteps(Array.isArray(json) ? json : json.steps, options);
}

export function variants(steps) {
  const multi = steps.find(s => s.points);
  if (!multi) return [{name: "default", steps}];
  return multi.points.map(at => ({
    name: "y" + at, steps: steps.map(s => s === multi ? {tap:s.tap, at,
      ...(s.after == null ? {} : {after:s.after}), ...(s.label ? {label:s.label} : {})} : s),
  }));
}

export const failed = step => step.pass === false || !!step.error || !!step.coveredAtTap || !!step.missed;
const squeeze = s => String(s).replace(/\s+/g," ").trim();
async function inspect(page, step) {
  const loc = page.locator(step.expect);
  const count = await loc.count();
  const url = new URL(page.url());
  const actual = { count, visible: false, url: url.pathname + url.hash };
  const needsOne = Object.keys(step).some(k => !["expect","label","timeout","count","url","after"].includes(k));
  if (needsOne && count > 1) throw Error("Ambiguous expectation matched " + count + " elements");
  if (count === 1 && needsOne) Object.assign(actual, await loc.evaluate(e => {
    const cover = __um.cover(e);
    const aria = key => e.getAttribute("aria-" + key);
    const state = key => aria(key) !== null ? aria(key) === "true" : typeof e[key] === "boolean" ? e[key] : undefined;
    return {
      visible: __um.visible(e) && __um.onScreen(e.getBoundingClientRect()) && cover.share < 0.4,
      focused: document.activeElement === e || e.contains(document.activeElement), cover,
      value: e.value === undefined ? undefined : String(e.value),
      exactText: (e.innerText ?? e.textContent ?? "").replace(/\s+/g," ").trim(),
      checked: state("checked"), expanded: state("expanded"), selected: state("selected"),
      disabled: e.matches(":disabled") || aria("disabled") === "true",
    };
  }, null, { timeout: 750 }));
  const mismatch = actions.expect.filter(k => {
    if (!owns(step,k) || k === "timeout") return false;
    if (k === "contains") return actual.exactText == null || !actual.exactText.includes(squeeze(step[k]));
    if (k === "exactText") return actual[k] !== squeeze(step[k]);
    return actual[k] !== (k === "value" ? String(step[k]) : step[k]);
  });
  // Avoid copying input values or full page text into telemetry.
  const {value, exactText, ...summary} = actual;
  if (step.url === undefined) delete summary.url;
  return { ...summary, mismatch };
}

async function check(page, step) {
  const until = Date.now() + (step.timeout ?? 2500);
  for (;;) {
    const result = await inspect(page, step);
    if (!result.mismatch.length || Date.now() >= until) return result;
    await page.waitForTimeout(100);
  }
}

// Record what receives the press and the release, not just the initial hit test.
async function pressAt(page, dev, step, r, shot) {
  const loc = page.locator(step.tap);
  await loc.scrollIntoViewIfNeeded();
  await page.waitForTimeout(100);
  const point = await loc.evaluate((e, fy) => {
    if (!__um.visible(e) || e.matches(":disabled,[aria-disabled=true]")) throw Error("Target hidden or disabled");
    const b = __um.mainRect(e), x = b.left + b.width/2, y = b.top + b.height*fy;
    const hit = document.elementFromPoint(x,y), v = window.visualViewport;
    const intended=t=>!!t && (e===t || e.contains(t) || e.labels && [...e.labels].some(l=>l.contains(t)) ||
      (e.tagName==="LABEL" && e.control===t));
    window.__umPress?.controller.abort();
    const trace = window.__umPress = {controller:new AbortController(), events:[]};
    for (const name of ["pointerdown","focusout","pointerup","click"]) {
      document.addEventListener(name, ev => trace.events.push({
        name, target:__um.label(ev.target)||ev.target.tagName, intended:!!intended(ev.target),
        top:e.getBoundingClientRect().top, t:performance.now(),
      }), {capture:true,signal:trace.controller.signal});
    }
    return { hit:hit && __um.label(hit), covered:!intended(hit), top:b.top,
      x:(x-(v?.offsetLeft||0))*(v?.scale||1), y:(y-(v?.offsetTop||0))*(v?.scale||1) };
  },step.at ?? 0.5);
  r.press = point;
  r.coveredAtTap = point.covered;
  if (shot) await page.screenshot({path:r.beforeShot=shot.replace(".png","-before.png")});
  if (point.covered) return; // Do not activate the covering element.
  if (dev.mobile) await page.touchscreen.tap(point.x, point.y);
  else await page.mouse.click(point.x, point.y);
  await page.waitForTimeout(120);
  r.events = await page.evaluate(() => {
    window.__umPress.controller.abort();
    return window.__umPress.events;
  });
  r.missed = r.events.some(e => ["pointerup","click"].includes(e.name) && !e.intended) &&
    !r.events.some(e => e.name === "click" && e.intended);
}

export async function runSteps(page, dev, steps, opts = {}) {
  validateSteps(steps);
  const results = [];
  for (const [i, step] of steps.entries()) {
    const r = {i:i+1, step: Object.hasOwn(step, "value") ? {...step,value:"[omitted]"} : step};
    const shot = opts.shotDir && path.join(opts.shotDir,(opts.prefix || "step")+"-"+String(i+1).padStart(2,"0")+".png");
    const start = Date.now();
    try {
      await opts.beforeStep?.(page,step,i);
      if (step.tap) await pressAt(page,dev,step,r,shot);
      else if (step.fill) await page.locator(step.fill).fill(String(step.value));
      else if (step.hover) {
        if (dev.mobile) throw Error("Hover requires a pointer profile");
        await page.locator(step.hover).hover();
      }
      else if (step.press) await page.keyboard.press(step.press);
      else if (step.select) await page.locator(step.select).selectOption(String(step.value));
      else if (step.text) {
        const count = await page.locator(step.text).evaluateAll((els, [v,all]) => {
          (all ? els : els.slice(0,1)).forEach(e => e.textContent = v);
          return els.length;
        },[String(step.value),step.all !== false]);
        if (!count) throw Error("No element matches");
      } else if (step.scroll !== undefined) {
        if (typeof step.scroll === "number") await page.evaluate(y => __um.jump(y),step.scroll);
        else await page.locator(step.scroll).evaluate(e => e.scrollIntoView({block:"center",behavior:"instant"}));
      } else if (step.wait !== undefined) await page.waitForTimeout(step.wait);
      if (step.after != null || (!step.expect && step.wait == null)) await page.waitForTimeout(step.after ?? 350);
      if (step.expect) {
        r.expect = await check(page,step);
        r.pass = !r.expect.mismatch.length;
      }
      if (!opts.quiet) r.after = await page.evaluate(() => {
        const e=document.activeElement;
        return {scrollY, focused:e && e !== document.body ? {label:__um.label(e),cover:__um.cover(e)} : null,
          messages:[...document.querySelectorAll("[role=alert],[aria-live],[aria-invalid=true],.error")].filter(x=>__um.visible(x)).map(__um.label)};
      });
      await opts.afterStep?.(page,r,i);
    } catch (e) { r.error = e.message.split("\n")[0].slice(0,200); r.pass=false; }
    if (shot) {
      try { await page.screenshot({path:shot}); r.shot=shot; }
      catch { r.error="Could not capture step evidence"; r.pass=false; }
    }
    r.elapsedMs=Date.now()-start;
    results.push(r);
    if (failed(r)) break;
  }
  return results;
}
