// ui-measure position checks: the small position problems an owner spots by eye after "it's finished".
// Card content sitting off centre, one card's extra line leaving empty space, a card alone on the last row,
// icons off the middle of their words, buttons not sitting evenly in a rounded bar, short labels breaking onto
// two lines, cut-off field hints, and dividers out of line from row to row.
// Runs inside the page after the HELPERS of lib.mjs (window.__um). Only measures; changes nothing.
// Returns { findings: [{ check, lane, path, label, text, detail, nums }] }.
(() => {
  const out = [], flagged = new WeakMap();   // element -> checks already reported for it
  const was = (el, check) => !!flagged.get(el)?.has(check);
  const R = e => e.getBoundingClientRect();
  const css = e => getComputedStyle(e);
  const num = v => parseFloat(v) || 0;
  const r1 = v => Math.round(v * 10) / 10;
  const px = v => `${r1(v)}px`;
  const add = (check, lane, el, detail, nums = {}, extra = {}) => {
    if (!flagged.has(el)) flagged.set(el, new Set()); flagged.get(el).add(check);
    out.push({ check, lane, path: __um.path(el), label: __um.label(el), text: __um.txt(el).slice(0, 50), detail, nums, ...extra });
  };
  const shown = (e, s = css(e)) => __um.visible(e, s);

  // colours in any syntax (rgb, hex, oklch, color-mix), read back through a 1-pixel canvas
  const cv = document.createElement("canvas"); cv.width = cv.height = 1;
  const g = cv.getContext("2d", { willReadFrequently: true }), colours = new Map();
  const rgba = c => {
    if (colours.has(c)) return colours.get(c);
    g.clearRect(0, 0, 1, 1); g.fillStyle = "#0000"; g.fillStyle = c; g.fillRect(0, 0, 1, 1);
    const d = g.getImageData(0, 0, 1, 1).data, v = [d[0], d[1], d[2], d[3] / 255];
    colours.set(c, v); return v;
  };
  const behind = el => { for (let a = el.parentElement; a; a = a.parentElement) { const c = rgba(css(a).backgroundColor); if (c[3] > 0.5) return c; } return [255, 255, 255, 1]; };
  // does a person see this box's edge: a border, a shadow, a picture, or a fill unlike what is behind it
  const showsEdge = (el, s = css(el)) => s.boxShadow !== "none" || (s.backgroundImage !== "none" && !/text/.test(s.backgroundClip + s.webkitBackgroundClip))   // gradient-filled words are not a box
    || (() => { if (/text/.test(s.backgroundClip + s.webkitBackgroundClip)) return false; const c = rgba(s.backgroundColor); if (c[3] <= 0.1) return false; const b = behind(el); return c.slice(0, 3).some((v, i) => Math.abs(v - b[i]) > 6); })()
    || ["Top", "Right", "Bottom", "Left"].some(k => num(s[`border${k}Width`]) > 0 && s[`border${k}Style`] !== "none" && rgba(s[`border${k}Color`])[3] > 0.1);
  const radius = (s, corner, r) => Math.min(num(s[`border${corner}Radius`]), r.height / 2, r.width / 2);

  // what a person sees inside el: lines of text, pictures, and small filled boxes (buttons, badges).
  // Extras placed with position absolute or fixed (ribbons, corner badges, screen-reader text) are left out;
  // parts cropped by a clipping box are cut away.
  const rg = document.createRange();
  const inkOf = (el, { pics = true, boxes = true } = {}) => {
    const ink = [], er = R(el);
    const clip = (q, from) => {
      let l = q.left, t = q.top, r = q.right, b = q.bottom;
      for (let a = from; a; a = a === el ? null : a.parentElement) {
        const s = css(a), c = R(a);
        if (s.overflowX !== "visible") { l = Math.max(l, c.left); r = Math.min(r, c.right); }
        if (s.overflowY !== "visible") { t = Math.max(t, c.top); b = Math.min(b, c.bottom); }
      }
      return r - l > 0.5 && b - t > 0.5 ? { left: l, top: t, right: r, bottom: b, width: r - l, height: b - t } : null;
    };
    const walk = node => {
      for (const n of node.childNodes) {
        if (n.nodeType === 3) {
          if (!n.textContent.trim()) continue;
          rg.selectNodeContents(n);
          for (const q of rg.getClientRects()) if (q.width > 0.5 && q.height > 0.5) { const c = clip(q, n.parentElement); if (c) ink.push({ ...c, kind: "text", node: n }); }
        } else if (n.nodeType === 1) {
          const s = css(n);
          if (s.display === "none" || s.visibility === "hidden" || +s.opacity <= 0.05 || /absolute|fixed/.test(s.position)) continue;
          if (/^(img|svg|video|canvas|picture|iframe|input|select|textarea|object)$/.test(n.localName)) {
            if (pics) { const c = clip(R(n), n.parentElement); if (c) ink.push({ ...c, kind: "pic", node: n }); }
            continue;
          }
          if (boxes && showsEdge(n, s)) { const q = R(n); if (q.width < er.width * 0.9 || q.height < er.height * 0.9) { const c = clip(q, n.parentElement); if (c) ink.push({ ...c, kind: "box", node: n }); } }
          walk(n);
        }
      }
    };
    walk(el);
    return ink;
  };
  const union = rs => rs.length ? { left: Math.min(...rs.map(q => q.left)), top: Math.min(...rs.map(q => q.top)), right: Math.max(...rs.map(q => q.right)), bottom: Math.max(...rs.map(q => q.bottom)) } : null;
  // lines of text: pieces that share most of their height are on one line (a big number and a small unit side by side)
  const linesOf = ink => {
    const L = [];
    for (const q of ink.filter(q => q.kind === "text").sort((a, b) => a.top - b.top)) {
      const l = L.find(l => Math.min(l.bottom, q.bottom) - Math.max(l.top, q.top) > 0.5 * Math.min(l.bottom - l.top, q.height));
      if (l) { l.top = Math.min(l.top, q.top); l.bottom = Math.max(l.bottom, q.bottom); } else L.push({ top: q.top, bottom: q.bottom });
    }
    return L;
  };
  const tg = document.createElement("canvas").getContext("2d");
  const fontOf = s => `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
  // the width text needs on one line: each piece measured in its own font
  const needOf = el => {
    let w = 0; const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let t; (t = tw.nextNode());) {
      const p = t.parentElement, s = css(p); if (s.display === "none" || /absolute|fixed/.test(s.position)) continue;
      let txt = t.textContent.replace(/\s+/g, " "); tg.font = fontOf(s);
      if (s.textTransform === "uppercase") txt = txt.toUpperCase(); else if (s.textTransform === "lowercase") txt = txt.toLowerCase();
      else if (s.textTransform === "capitalize") txt = txt.replace(/\b\w/g, c => c.toUpperCase());
      w += tg.measureText(txt).width + (s.letterSpacing === "normal" ? 0 : num(s.letterSpacing) * txt.length);
    }
    return w;
  };

  // the width a label has: the inside of the block it sits in
  const roomOf = e => { let b = e; while (b.parentElement && /^inline$|^contents$/.test(css(b).display)) b = b.parentElement; const s = css(b);
    return R(b).width - num(s.paddingLeft) - num(s.paddingRight) - num(s.borderLeftWidth) - num(s.borderRightWidth); };

  // ---------- repeated cards: centring, an extra line, a card alone on its row ----------
  const STATE = /^(is-|has-|js-)|active|selected|current|checked|open|chosen|focus|hover|disabled|picked|^on$|^off$|show$|hidden|visible|animate|aos|wow|fade|in-view|loaded/i;
  const sig = e => e.localName + "." + [...e.classList].filter(c => !STATE.test(c) && !/\d{3,}/.test(c)).sort().join(".");
  // the box a person sees as the card: the item itself, or the one child that fills it
  const cardOf = item => {
    let e = item;
    for (let d = 0; d < 3 && e; d++) {
      if (showsEdge(e)) return e;
      const kids = [...e.children].filter(k => shown(k)); if (kids.length !== 1) return null;
      const r = R(e), q = R(kids[0]); if (q.width < r.width * 0.9 || q.height < r.height * 0.9) return null;
      e = kids[0];
    }
    return null;
  };
  const groups = [];
  for (const p of document.querySelectorAll("body *")) {
    if (p.children.length < 2) continue;
    const ps = css(p); if (!shown(p, ps)) continue;
    const by = new Map();
    for (const k of p.children) { const s = css(k); if (/absolute|fixed/.test(s.position) || !shown(k, s)) continue; const key = sig(k); if (!by.has(key)) by.set(key, []); by.get(key).push(k); }
    for (const items of by.values()) if (items.length >= 2) groups.push({ p, ps, items });
  }
  for (const { p, ps, items: els } of groups) {
    const items = els.map(it => ({ it, r: R(it) }));
    const rows = [];
    for (const x of [...items].sort((a, b) => a.r.top - b.r.top || a.r.left - b.r.left)) {
      const row = rows.find(w => Math.abs(w.top - x.r.top) <= 2);
      if (row) row.items.push(x); else rows.push({ top: x.r.top, items: [x] });
    }

    // a card alone on the last row of a grid (4 packs in 3 columns)
    if (items.length >= 3 && rows.length >= 2 && (/grid/.test(ps.display) || (/flex/.test(ps.display) && /wrap/.test(ps.flexWrap)))
      && items.every(x => x.r.width >= 80 && x.r.height >= 60)) {
      const n = rows.map(w => w.items.length), last = rows[rows.length - 1].items[0];
      const ws = items.map(x => x.r.width).sort((a, b) => a - b), med = ws[ws.length >> 1];
      if (n[n.length - 1] === 1 && n.slice(0, -1).every(v => v >= 2) && Math.abs(last.r.width - med) <= med * 0.15)
        add("grid-orphan", "your-call", last.it, `${items.length} items in rows of ${n.join(" + ")}: the last one sits alone on its row`, { rows: n });
    }

    // cards that share a row and a height: the row's tallest content sets the height of all of them
    const cards = [];
    for (const row of rows) {
      if (row.items.length < 2) continue;
      const rc = row.items.map(x => ({ ...x, c: cardOf(x.it) }));
      if (rc.some(x => !x.c)) continue;
      const cr = rc.map(x => R(x.c));
      if (Math.max(...cr.map(q => q.height)) - Math.min(...cr.map(q => q.height)) > 1 || cr.some(q => q.height < 36 || q.height > innerHeight * 0.8 || q.width < 48)) continue;
      const got = rc.map((x, i) => { const ink = inkOf(x.c), u = union(ink); return u && { ...x, cr: cr[i], ink, u, above: u.top - cr[i].top, below: cr[i].bottom - u.bottom, lines: linesOf(ink) }; });
      if (got.some(x => !x)) continue;
      got.forEach(x => { x.imb = x.above - x.below; });
      row.cards = got; cards.push(...got);
    }
    if (!cards.length) continue;
    const quiet = new Set();
    // one card (or a few) with a line the others lack makes the whole row taller and leaves the others with empty space
    for (const row of rows) {
      const rc = row.cards; if (!rc) continue;
      const L = rc.map(x => x.lines.length), maxL = Math.max(...L), most = rc.filter(x => x.lines.length === maxL), others = rc.filter(x => x.lines.length < maxL);
      if (!others.length || most.length * 2 > rc.length) continue;
      if (maxL > 8 || maxL - Math.max(...others.map(o => o.lines.length)) > 2) continue;   // long texts of different lengths: different content, not an extra line
      const empty = Math.min(...others.map(o => o.below)) - Math.max(...most.map(m => m.below));
      if (empty < 6) continue;
      const slot = (t, card) => { const parts = []; for (let e = t.parentElement; e && e !== card; e = e.parentElement) parts.unshift(sig(e)); return parts.join(">"); };
      const theirs = new Set(others.flatMap(o => o.ink.filter(q => q.kind === "text").map(q => slot(q.node, o.c))));
      for (const m of most) {
        const only = [...new Set(m.ink.filter(q => q.kind === "text" && !theirs.has(slot(q.node, m.c))).map(q => q.node))].map(t => t.textContent.trim().replace(/\s+/g, " ")).filter(Boolean);
        const why = only.length ? `has a line the other cards in its row don't ("${only.join(" ").slice(0, 40)}")` : `its words take ${maxL} lines while the others take ${Math.max(...others.map(o => o.lines.length))}`;
        add("row-extra-line", "your-call", m.c, `${why}, so the row is taller and ${others.length} other card(s) get about ${Math.round(empty)}px of empty space at the bottom`, { lines: maxL, emptyPx: Math.round(empty) });
      }
      rc.forEach(x => quiet.add(x.c));
    }
    // content off centre: compare each card's (space above - space below) with the usual card of the same style
    if (cards.length >= 3) {
      const cnt = new Map(); for (const c of cards) { const k = Math.round(c.imb); cnt.set(k, (cnt.get(k) || 0) + 1); }
      const usual = [...cnt].sort((a, b) => b[1] - a[1] || Math.abs(a[0]) - Math.abs(b[0]))[0][0];
      const like = cards.filter(c => Math.abs(c.imb - usual) <= 1.5);
      // only when the usual card of this style is balanced (centred, or filled by its content): in a style whose cards
      // all start at the top and end ragged, a card with more words is not off centre
      if (like.length >= 2 && Math.abs(usual) <= 3) for (const c of cards) {
        if (quiet.has(c.c) || Math.abs(c.imb - usual) <= 1.5) continue;
        const off = (c.imb - usual) / 2;
        add("card-off-centre", "your-call", c.c, `its content sits ${px(Math.abs(off))} ${off < 0 ? "higher" : "lower"} than in the ${like.length} other cards like it: ${px(c.above)} above and ${px(c.below)} below, where theirs is ${px(like[0].above)} and ${px(like[0].below)}`,
          { offPx: r1(off), above: r1(c.above), below: r1(c.below), usualAbove: r1(like[0].above), usualBelow: r1(like[0].below) });
      }
    }
    // a short label inside a card breaking onto two lines (1-2 words always; 3 words when the same label in a neighbour fits on one)
    const labelsIn = c => [...c.c.querySelectorAll("*")].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && shown(e) && !/absolute|fixed/.test(css(e).position));
    for (const c of cards) for (const e of labelsIn(c)) {
      const t = (e.innerText || "").trim().replace(/\s+/g, " "), words = t.split(" ").length;
      if (!t || words > 3 || t.length > 28 || was(e, "label-wraps")) continue;
      const L = linesOf(inkOf(e, { pics: false, boxes: false })).length; if (L < 2) continue;
      const same = cards.filter(o => o !== c).map(o => [...o.c.querySelectorAll(e.localName)].find(x => sig(x) === sig(e))).filter(Boolean);
      if (words === 3 && !same.some(x => linesOf(inkOf(x, { pics: false, boxes: false })).length === 1)) continue;
      add("label-wraps", "your-call", e, `"${t}" breaks onto ${L} lines: it needs about ${Math.ceil(needOf(e))}px on one line and has ${Math.floor(roomOf(e))}px`, { need: Math.ceil(needOf(e)), room: Math.floor(roomOf(e)), lines: L });
    }
  }

  // ---------- an icon off the middle of its words ----------
  // The middle of the capital letters, not of the text box: the box includes room above the capitals and below the baseline.
  for (const ic of document.querySelectorAll("svg, img")) {
    if (ic.ownerSVGElement || !shown(ic)) continue;
    const r = R(ic); if (r.width < 8 || r.height < 8 || r.width > 40 || r.height > 40) continue;
    // the words beside it: a neighbour node on the same line, going up while the icon sits alone in a wrapper
    let host = ic;
    for (let d = 0; d < 2 && host.parentElement; d++) {
      const p = host.parentElement;
      if ([...p.childNodes].some(n => n !== host && (n.nodeType === 3 ? n.textContent.trim() : n.nodeType === 1 && shown(n)))) break;
      host = p;
    }
    const near = [];
    for (const dir of ["nextSibling", "previousSibling"]) {
      let n = host[dir];
      while (n && ((n.nodeType === 3 && !n.textContent.trim()) || (n.nodeType === 1 && (!shown(n) || /absolute|fixed/.test(css(n).position))) || n.nodeType === 8)) n = n[dir];
      if (!n) continue;
      const texts = n.nodeType === 3 ? [n] : (() => { const a = [], w = document.createTreeWalker(n, NodeFilter.SHOW_TEXT); for (let t; (t = w.nextNode());) if (t.textContent.trim() && shown(t.parentElement)) a.push(t); return a; })();
      const t = dir === "nextSibling" ? texts[0] : texts[texts.length - 1]; if (!t) continue;
      rg.selectNodeContents(t); const qs = [...rg.getClientRects()].filter(q => q.width > 0.5);
      if (!qs.length) continue;
      // words on more than one line after the icon (a list of rules with an icon each): the icon belongs on the first line
      const multi = qs.some(q => Math.abs(q.top - qs[0].top) > 1); if (multi && dir !== "nextSibling") continue;
      const q = dir === "nextSibling" ? qs[0] : qs[qs.length - 1], gap = dir === "nextSibling" ? q.left - r.right : r.left - q.right;
      if (gap < -1 || gap > 20 || Math.min(q.bottom, r.bottom) - Math.max(q.top, r.top) <= 0) continue;
      if (t.parentElement.closest("[aria-hidden=true], [inert]")) continue;   // the words of a drawing
      near.push({ t, q, long: multi || t.textContent.trim().length > 30 });
    }
    const w = near.find(x => /[A-Z0-9]/.test(x.t.textContent)); if (!w) continue;   // no capitals or digits: nothing to centre on
    // font metrics, measured 50 times larger and scaled back (the browser rounds them to whole pixels). Checked against
    // screen pixels at 4x zoom: within about 0.5px, so 0.5-1px is only noted (info) and 1px or more is your-call.
    const s = css(w.t.parentElement), BIG = 50; tg.font = `${s.fontStyle} ${s.fontWeight} ${num(s.fontSize) * BIG}px ${s.fontFamily}`;
    const caps = (w.t.textContent.match(/[A-Z0-9]/g) || []).join(""), mc = tg.measureText(caps), mt = tg.measureText(w.t.textContent);
    const content = mt.fontBoundingBoxAscent + mt.fontBoundingBoxDescent; if (!content || !mc.actualBoundingBoxAscent) continue;
    const k = w.q.height / content, capMid = w.q.top + mt.fontBoundingBoxAscent * k - mc.actualBoundingBoxAscent * k / 2;
    let iconMid = (r.top + r.bottom) / 2;
    if (ic.localName === "svg") try {   // the drawn shape, not the box around it
      const b = ic.getBBox(), m = ic.getScreenCTM();
      if (b.height > 0 && m) { const y = (new DOMPoint(b.x, b.y).matrixTransform(m).y + new DOMPoint(b.x + b.width, b.y + b.height).matrixTransform(m).y) / 2; if (y >= r.top - 1 && y <= r.bottom + 1) iconMid = y; }
    } catch {}
    const diff = iconMid - capMid;
    if (w.long) {   // an icon centred on the whole block of words (a logo beside a two-line title) is a choice, not a slip
      rg.selectNodeContents(w.t); const all = [...rg.getClientRects()].filter(q => q.width > 0.5);
      if (Math.abs(iconMid - (Math.min(...all.map(q => q.top)) + Math.max(...all.map(q => q.bottom))) / 2) <= 1.5) continue;
    }
    if (w.long ? Math.abs(diff) >= 2 : Math.abs(diff) > 0.5) {   // 1px and more is easy to see; half a pixel to 1px is noted for a careful pass. Beside a sentence, only 2px and more
      const words = w.t.textContent.trim().replace(/\s+/g, " ").slice(0, 30);
      add("icon-off-centre", Math.abs(diff) >= 1 ? "your-call" : "info", ic, `the icon's middle is ${px(Math.abs(diff))} ${diff > 0 ? "below" : "above"} the middle of the capital letters ${w.long ? "of the first line " : ""}of "${words}"`, { offPx: r1(diff) }, { text: words });
    }
  }

  // ---------- a button tucked into a rounded bar or box: even space around it, corners that follow the box ----------
  for (const c of document.querySelectorAll("button, a[href], input[type=submit], input[type=button], [role=button]")) {
    const cs = css(c); if (!shown(c, cs) || cs.display === "inline" || !showsEdge(c, cs)) continue;
    const cr = R(c); if (cr.height < 20 || cr.height > 72) continue;
    let box = null;
    for (let a = c.parentElement, d = 0; a && a !== document.body && d < 4; a = a.parentElement, d++) if (showsEdge(a)) { box = a; break; }
    if (!box) continue;
    const bs = css(box), br = R(box);
    if (br.height > Math.max(cr.height * 2.2, cr.height + 40)) continue;   // a section with a button in it, not a bar around one
    const inner = { l: br.left + num(bs.borderLeftWidth), t: br.top + num(bs.borderTopWidth), r: br.right - num(bs.borderRightWidth), b: br.bottom - num(bs.borderBottomWidth) };
    const gT = cr.top - inner.t, gB = inner.b - cr.bottom, gL = cr.left - inner.l, gR = inner.r - cr.right;
    const atRight = gR <= gL, gE = atRight ? gR : gL, side = atRight ? "right" : "left";
    const rB = radius(bs, atRight ? "TopRight" : "TopLeft", br), rC = radius(cs, atRight ? "TopRight" : "TopLeft", cr);
    if (rB < 6 || Math.min(gT, gB, gE) < -0.5 || Math.max(gT, gB, gE) > 16) continue;   // only a button nested in a rounded box's end
    const issues = [];
    if (Math.max(gT, gB, gE) - Math.min(gT, gB, gE) > 1) issues.push(`uneven space around it: ${px(gT)} above, ${px(gB)} below, ${px(gE)} on the ${side}`);
    const gap = Math.min(gT, gE);
    if (gap < rB) { const want = Math.max(rB - gap, 0); if (Math.abs(rC - want) > 2) issues.push(`its corners are ${px(rC)} round inside a ${px(rB)} round box with a ${px(gap)} gap; about ${px(want)} would follow the box's curve`); }
    // a floating bar: the bar's own content at the far end should start as close to the edge as the button does
    if (/fixed|sticky/.test(bs.position)) {
      const u = union(inkOf(box).filter(q => !c.contains(q.node)));
      if (u) { const gS = atRight ? u.left - inner.l : inner.r - u.right; if (gS < 40 && Math.abs(gS - gE) > 1) issues.push(`the bar's content starts ${px(gS)} from its ${atRight ? "left" : "right"} edge, the button ${px(gE)} from its ${side}`); }
    }
    if (issues.length) add("button-inset", "your-call", c, issues.join("; "), { above: r1(gT), below: r1(gB), end: r1(gE), radius: r1(rC), boxRadius: r1(rB) });
  }

  // ---------- short labels on controls and chips that break onto two lines ----------
  for (const e of document.querySelectorAll("button, [role=button], [role=tab], th, summary, a[href], span, div, li, label")) {
    const tc = e.textContent.trim(); if (!tc || tc.length > 60 || was(e, "label-wraps")) continue;
    const s = css(e); if (!shown(e, s) || /absolute|fixed/.test(s.position)) continue;
    if (num(s.fontSize) > 20) continue;   // headline-size words may wrap; labels are small
    if (s.display === "inline" && needOf(e) <= roomOf(e)) continue;   // words running in a sentence that wrap because they start mid-line
    const control = e.matches("button, [role=button], [role=tab], th, summary") || (e.matches("a[href]") && showsEdge(e, s));
    // a chip or badge: a small box with a few words of its own and no blocks inside
    const chip = !control && !e.matches("a[href]") && e.children.length <= 2 && R(e).width <= 260 && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())
      && ![...e.children].some(k => !/^inline/.test(css(k).display)) && showsEdge(e, s);
    if (!control && !chip) continue;
    const t = (e.innerText || "").trim().replace(/\s+/g, " ");
    if (!t || t.split(" ").length > 4 || t.length > 32) continue;
    const L = linesOf(inkOf(e, { pics: false, boxes: false })).length; if (L < 2) continue;
    add("label-wraps", "your-call", e, `"${t}" breaks onto ${L} lines: it needs about ${Math.ceil(needOf(e))}px on one line and has ${Math.floor(roomOf(e))}px`, { need: Math.ceil(needOf(e)), room: Math.floor(roomOf(e)), lines: L });
  }

  // ---------- a field hint (placeholder) cut off at its end ----------
  for (const i of document.querySelectorAll("input:not([type]), input[type=text], input[type=email], input[type=tel], input[type=search], input[type=url], input[type=password]")) {
    if (!i.placeholder || i.value || !shown(i)) continue;
    const s = css(i), ps = getComputedStyle(i, "::placeholder");
    tg.font = fontOf(ps.fontSize ? ps : s);
    const need = tg.measureText(i.placeholder).width + (ps.letterSpacing && ps.letterSpacing !== "normal" ? num(ps.letterSpacing) * i.placeholder.length : 0);
    const room = i.clientWidth - num(s.paddingLeft) - num(s.paddingRight);
    if (room > 0 && need > room + 2) add("placeholder-cut", "proven", i, `the hint "${i.placeholder.slice(0, 40)}" needs ${Math.ceil(need)}px but the field has ${Math.floor(room)}px for it: the end is cut off`, { need: Math.ceil(need), room: Math.floor(room) });
  }

  // ---------- dividers out of line from row to row ----------
  // Rows of the same style stacked in a column, each split into columns by thin lines: the lines should share one x.
  for (const { p, items } of groups) {
    const rs = items.map(it => ({ it, r: R(it) }));
    if (new Set(rs.map(x => Math.round(x.r.top))).size !== rs.length) continue;   // not stacked
    if (rs.some(x => Math.abs(x.r.left - rs[0].r.left) > 1 || Math.abs(x.r.width - rs[0].r.width) > 1)) continue;
    const lines = rs.map(({ it, r }) => {
      let row = it; const kids0 = [...row.children].filter(k => shown(k));
      if (kids0.length === 1) row = kids0[0];
      const s = css(row); if (!(/flex/.test(s.display) && s.flexDirection.startsWith("row")) && !/grid/.test(s.display)) return null;
      const xs = [];
      for (const k of row.children) {
        const ks = css(k); if (!shown(k, ks) || /absolute|fixed/.test(ks.position)) continue;
        const q = R(k), line = side => num(ks[`border${side}Width`]) > 0 && ks[`border${side}Style`] !== "none" && rgba(ks[`border${side}Color`])[3] > 0.1;
        if (q.width <= 3 && q.height >= r.height * 0.4 && rgba(ks.backgroundColor)[3] > 0.1) xs.push((q.left + q.right) / 2);
        else if (!line("Top") && !line("Bottom")) {   // a line down one side only: a column divider, not the frame of a box
          if (line("Left") && q.left > r.left + 2) xs.push(q.left); if (line("Right") && q.right < r.right - 2) xs.push(q.right);
        }
      }
      return xs;
    });
    if (lines.some(x => !x || !x.length) || new Set(lines.map(x => x.length)).size !== 1) continue;
    const spread = lines[0].map((_, i) => { const v = lines.map(x => x[i]); return Math.max(...v) - Math.min(...v); });
    const worst = Math.max(...spread);
    if (worst > 1) {
      const i = spread.indexOf(worst);
      add("dividers-misaligned", "your-call", p, `${rs.length} rows of the same style, but divider ${i + 1} sits at ${lines.map(x => Math.round(x[i] - rs[0].r.left)).join(", ")}px from the left: ${px(worst)} out of line`, { spreadPx: r1(worst) });
    }
  }

  return { findings: out };
})()
