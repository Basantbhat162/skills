#!/usr/bin/env node
// Measure what you saw: boxes and key styles of the elements you name, at the widths you name, on a fresh page.
// Use it to prove (or drop) something spotted by eye in a screenshot: "the filter row is shorter than the cards".
// Usage: node measure.mjs <url-or-file> --sel ".filters" --sel ".cards" [--widths 390,768,1366] [--scroll 1200|".reviews"]
//        [--state steps.json] [--hide sel] [--shot <file.png>]
import fs from "node:fs";
import { args, list, targetUrl, launch, openPage, sizeDevice, readSteps, evidence } from "./lib.mjs";

const a = args();
try {
  const url = targetUrl(a._[0]);
  const sels = list(a.sel);
  if (!sels.length) throw new Error('Give at least one --sel "<css selector>".');
  const widths = (list(a.widths).length ? list(a.widths) : ["390", "768", "1366"]).map(sizeDevice);
  const state=readSteps(a.state);
  const browser = await launch();
  for (const d of widths) {
    const w=d.name.replace(/^w/,"");
    const { ctx, page, log } = await openPage(browser, url, d, { hide: list(a.hide), state });
    const r = await page.evaluate(([sels, scroll]) => {
      if (scroll !== undefined && scroll !== true) { if (/^\d+$/.test(scroll)) __um.jump(+scroll); else document.querySelector(scroll)?.scrollIntoView({ block: "start", behavior: "instant" }); }
      return { scrollY: Math.round(scrollY), items: sels.map(s => { const all = [...document.querySelectorAll(s)];
        return { sel: s, count: all.length, first: all.slice(0, 3).map(e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e);
          return { box: { left: +r.left.toFixed(2), right: +r.right.toFixed(2), top: +r.top.toFixed(2), bottom: +r.bottom.toFixed(2), width: +r.width.toFixed(2), height: +r.height.toFixed(2) },
            visible: __um.visible(e, c), coveredBy: __um.cover(e).by, text: __um.txt(e).slice(0, 40),
            style: { position: c.position, top: c.top, zIndex: c.zIndex, display: c.display, width: c.width, maxWidth: c.maxWidth, margin: c.margin, padding: c.padding, fontSize: c.fontSize, overflow: c.overflow } }; }) }; }) };
    }, [sels, a.scroll]);
    console.log(`\n== width ${w} (scrollY ${r.scrollY})`);
    if (!evidence(log).ready) console.warn("Incomplete assets",evidence(log));
    for (const it of r.items) {
      if (!it.count) { console.log(`  ${it.sel}: not found`); process.exitCode=3; continue; }
      for (const [i, e] of it.first.entries()) console.log(`  ${it.sel}${it.count > 1 ? ` [${i + 1}/${it.count}]` : ""}: x ${e.box.left}–${e.box.right} y ${e.box.top}–${e.box.bottom} (${e.box.width}×${e.box.height})${e.visible ? "" : " HIDDEN"}${e.coveredBy ? ` covered by ${e.coveredBy}` : ""} ${JSON.stringify(e.style)}${e.text ? ` "${e.text}"` : ""}`);
    }
    if (a.shot) {
      const file=String(a.shot).replace(/(\.png)?$/i,"-"+w+".png");
      fs.writeFileSync(file,await page.screenshot(),{flag:"wx"});
    }
    await ctx.close();
  }
  await browser.close();
} catch (e) { console.error(e.message); process.exit(e.code === "NO_PLAYWRIGHT" || e.code === "NO_BROWSER" ? 2 : 1); }
