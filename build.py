"""Build only public standings into site/. Run from the repository root."""
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

config = json.loads(Path("season.json").read_text())
year = int(config["year"])
labels = ["Top 10 teams", "Top 10 fundraisers"]
style = "font:16px/1.45 system-ui,Arial,sans-serif;color:#18384e;max-width:760px;margin:0 auto"
out = Path("site")
out.mkdir(exist_ok=True)

from scrape import collect
boards = collect(config["campaigns"])
stamp = "Updated " + datetime.now(timezone.utc).strftime("%b %d, %Y at %H:%M UTC")
sections = []
for label, records in zip(labels, boards):
    rows = ""
    for rank, (name, city, amount, profile) in enumerate(sorted(records, key=lambda r:(-r[2], r[0], r[1]))[:10], 1):
        rows += f'<tr><td>{rank}</td><th scope="row" style="text-align:left;padding:5px"><a href="{escape(profile, quote=True)}">{escape(name)}</a><small style="display:block;font-weight:400">{escape(city)}</small></th><td style="text-align:right;white-space:nowrap">${amount:,.2f}</td></tr>'
    table = f'<table aria-label="{label}" style="width:100%;border-collapse:collapse"><thead><tr><th>#</th><th style="text-align:left">Name / Walk</th><th style="text-align:right">Raised</th></tr></thead><tbody>{rows}</tbody></table>' if rows else '<p>Standings begin with the first funds raised.</p>'
    sections.append(f'<details style="margin:6px 0"><summary style="cursor:pointer;background:#04508b;color:white;border-radius:7px;padding:10px;font-weight:bold">{label}</summary>{table}</details>')
block = f'<section style="{style}"><strong>Walk4NF {year} · All-walk standings</strong>{"".join(sections)}<small>{stamp}</small></section>'
(out/"index.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Walk4NF standings</title>'+block+'</html>')
(out/"static-block.txt").write_text(block)
base = os.environ.get("PAGES_URL","").rstrip("/")
if base:
    url = escape(base+"/",quote=True)
    (out/"embed.txt").write_text(f'<iframe title="Walk4NF team and fundraiser standings" src="{url}" loading="lazy" style="width:100%;height:320px;border:0"></iframe>\n<p><a href="{url}" target="_blank" rel="noopener">Open full Walk4NF standings</a></p>')

# Each campaign block expands in the parent page. Only its table is remote.
table_css = """
*{box-sizing:border-box}body{margin:0;background:white;color:#11334e;font:16px/1.4 system-ui,Arial,sans-serif}
main{padding:0 clamp(8px,3vw,24px)}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:9px 5px;border-bottom:1px solid #e3ebef}
thead th{font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;color:#506779}
th[scope=row]{overflow-wrap:anywhere}td:first-child{color:#506779;width:13%}
th:last-child,td:last-child{text-align:right;white-space:nowrap}td:last-child{color:#04508b;font-weight:750}
small{display:block;font-size:.82rem;font-weight:450;color:#506779}
footer{padding:10px 5px;color:#506779;font-size:.8rem}
"""
snippets = []
for slug, label, column, records in zip(
    ("teams", "fundraisers"), ("Top 10 fundraising teams", "Top 10 individual fundraisers"),
    ("Team / Walk", "Fundraiser / Walk"), boards
):
    ranking = sorted(records, key=lambda row: (-row[2], row[0], row[1]))[:10]
    lines = []
    for position, (name, city, amount, profile) in enumerate(ranking, 1):
        lines.append(f'<tr><td>{position:02d}</td><th scope="row"><a href="{escape(profile, quote=True)}">{escape(name)}</a><small>{escape(city)}</small></th><td>${amount:,.2f}</td></tr>')
    table = (f'<table aria-label="{label}"><thead><tr><th>Rank</th><th>{column}</th><th>Raised</th></tr></thead>'
             f'<tbody>{"".join(lines)}</tbody></table>') if lines else '<p>Standings begin with the first funds raised.</p>'
    (out / f"{slug}.html").write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{label}</title><style>{table_css}</style><main>{table}<footer>Walk4NF {year} · {stamp}</footer></main></html>')
    row_links = []
    for pos in range(1, 11):
        key = f"{slug}-{pos}"
        landing = f"{slug}.html"
        if pos <= len(ranking):
            landing = ranking[pos-1][3]
        dest = escape(landing, quote=True)
        (out / f"{key}.html").write_text(f'<!doctype html><meta charset="utf-8"><title>Walk4NF profile</title><meta http-equiv="refresh" content="0;url={dest}"><a href="{dest}">Continue to Walk4NF page</a>')
        prefix = escape(base, quote=True)
        row_links.append(f'<a href="{prefix}/{key}.html" style="display:block"><img src="{prefix}/{key}.png" alt="Open {slug} rank {pos}" style="display:block;width:100%;height:auto"></a>')
    rows_html = "".join(row_links)
    if base:
        snippet = f'''<details style="width:100%;box-sizing:border-box;margin:8px 0;background:white;border:1px solid #c1d2e2;border-radius:15px;overflow:hidden;font-family:system-ui,Arial,sans-serif">
  <summary style="cursor:pointer;color:white;background:linear-gradient(105deg,#04508b,#006453 83%,#176a20);padding:15px 20px;font-size:20px;font-weight:700"><span style="display:inline-block;vertical-align:middle"><small style="display:block;font-size:13px;font-weight:600">Walk4NF · All walks</small>{label}</span></summary>
  <div style="max-width:580px;margin:auto"><img src="{prefix}/{slug}-header.png" alt="Rank, name, walk and amount raised" style="display:block;width:100%">{rows_html}<img src="{prefix}/{slug}-footer.png" alt="Standings update time" style="display:block;width:100%"></div>
  <p style="margin:8px 16px"><a href="{escape(base,quote=True)}/{slug}.html">View accessible standings table</a></p>
</details>'''
        snippets.append(snippet)
        (out / f"embed-{slug}.txt").write_text(snippet)
if snippets:
    (out / "embed.txt").write_text("\n".join(snippets))

# Render the same ranked HTML into sharp, responsive images for campaign blocks.
from playwright.sync_api import sync_playwright
with sync_playwright() as driver:
    browser = driver.chromium.launch(channel="chromium")
    page = browser.new_page(viewport={"width": 420, "height": 720}, device_scale_factor=2)
    for slug in ("teams", "fundraisers"):
        page.goto((out / f"{slug}.html").resolve().as_uri())
        page.locator("main").screenshot(path=str(out / f"{slug}.png"))
        rows = page.locator("tbody tr")
        if rows.count():
            page.locator("thead").screenshot(path=str(out / f"{slug}-header.png"))
        else:
            page.locator("main p").screenshot(path=str(out / f"{slug}-header.png"))
        page.locator("footer").screenshot(path=str(out / f"{slug}-footer.png"))
        for pos in range(1, 11):
            target = out / f"{slug}-{pos}.png"
            if pos <= rows.count():
                rows.nth(pos-1).screenshot(path=str(target))
            else:
                import base64
                target.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAA0gAAAABCAYAAADkWI7iAAAAGklEQVR4nO3BAQ0AAADCoPdP7WYOoAAAALgBDSEAAcHKDnwAAAAASUVORK5CYII="))
    browser.close()

# Campaign progress is an independent output; existing standings remain unchanged.
from progress import build_progress
build_progress(config, out, base)
