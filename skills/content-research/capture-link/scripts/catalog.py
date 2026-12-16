"""Private, offline library navigation and single-writer coordination."""

import hashlib
import os
import sqlite3
from contextlib import contextmanager
from html import escape
from urllib.parse import quote


@contextmanager
def writer(root):
    # OS locks are released on process death. Keep outside the user's source folder.
    import quota

    directory = quota.DB.parent / "locks"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()
    db = directory / (key + ".sqlite3")
    if db.resolve() != db:
        raise ValueError("Unexpected link in local lock folder.")
    conn = sqlite3.connect(db, timeout=0)
    try:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ValueError(
                "Library busy. Wait for the other capture to finish, then retry."
            ) from None
        yield
    finally:
        conn.close()


def page(entries):
    fields = ["platform", "channel", "language", "coverage", "visual_status"]
    filters = []
    for k in fields:
        options = "".join(
            "<option>" + escape(v) + "</option>"
            for v in sorted({str(r.get(k) or "Unknown") for r in entries})
        )
        filters.append(
            f'<label>{k.replace("_", " ").title()}<select><option value="">All</option>{options}</select></label>'
        )
    rows = []
    for r in entries:
        base = quote(r["path"].removesuffix("README.md"))
        attributes = " ".join(
            f'data-k{i}="{escape(str(r.get(k) or "Unknown"))}"' for i, k in enumerate(fields)
        )
        title = escape(r["title"] or r["id"])
        links = f'<a href="{base}visual-details.md">Visual notes</a>'
        if r["timeline"]:
            links += f' <a href="{base}timeline.md">Timeline</a>'
        if r["has_transcript"]:
            links += f' <a href="{base}transcript.md">Transcript</a>'
        rows.append(
            f'<tr {attributes}><td><a href="{base}README.md">{title}</a><small>{escape(r["id"])} · {escape(r["platform"])}</small></td><td>{escape(r["channel"] or "—")}</td><td>{escape(r["transcript"])}</td><td>{escape(r["coverage"])}<small>{escape(r["visual_status"])}</small></td><td>{links}<small>{escape(", ".join(r["topics"]))}</small></td></tr>'
        )
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Source library</title>
<style>
*{box-sizing:border-box}body{font:16px/1.5 system-ui;background:#f7f6f2;color:#1e3036;margin:4vw auto;width:min(94%,1180px)}
h1{font-size:clamp(2rem,5vw,3rem);letter-spacing:-.04em;margin:0 0 .5em}nav{display:flex;gap:12px;align-items:end;flex-wrap:wrap}label,small{display:block;font-size:13px;color:#455e62}
input,select{display:block;padding:.65em;margin-top:.3em;font:inherit;font-size:15px;background:white;border:1px solid #bacac6;border-radius:6px;max-width:220px}
table{border-collapse:collapse;width:100%;background:white;text-align:left}td,th{padding:1em;border-bottom:1px solid #d9dfdd;vertical-align:top;overflow-wrap:anywhere}th{background:#143b3e;color:#fff}td:first-child{width:33%;font-weight:600}a{color:#00675b;text-underline-offset:3px}td:last-child a{display:inline-block;margin-right:.5em}main{overflow:auto}small{margin-top:.35em}p{font-weight:600}
</style><h1>Source library</h1><nav><label>Search<input type="search" placeholder="Title, creator, ID or topic"></label>"""
        + "".join(filters)
        + """</nav><p aria-live="polite"></p><main><table><thead><tr><th>Source</th><th>Creator</th><th>Speech</th><th>Coverage</th><th>Files and topics</th></tr></thead><tbody>"""
        + "".join(rows)
        + """</tbody></table></main>
<script>
const search=document.querySelector('input'),filters=[...document.querySelectorAll('select')],rows=[...document.querySelectorAll('tbody tr')];
function update(){
 const q=search.value.trim().toLocaleLowerCase();
 let count=0;
 for(const row of rows){
  row.hidden=!row.textContent.toLocaleLowerCase().includes(q)||filters.some((s,i)=>s.value&&s.value!==row.dataset['k'+i]);
  if(!row.hidden)count++;
 }
 document.querySelector('p').textContent=count+' of '+rows.length+' sources';
}
document.addEventListener('input',update);update();
</script></html>"""
    )
