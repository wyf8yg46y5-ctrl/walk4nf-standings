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
    for rank, (name, city, amount) in enumerate(sorted(records, key=lambda r:(-r[2], r[0], r[1]))[:10], 1):
        rows += f'<tr><td>{rank}</td><th scope="row" style="text-align:left;padding:5px">{escape(name)}<small style="display:block;font-weight:400">{escape(city)}</small></th><td style="text-align:right;white-space:nowrap">${amount:,.2f}</td></tr>'
    table = f'<table aria-label="{label}" style="width:100%;border-collapse:collapse"><thead><tr><th>#</th><th style="text-align:left">Name / Walk</th><th style="text-align:right">Raised</th></tr></thead><tbody>{rows}</tbody></table>' if rows else '<p>Standings begin with the first funds raised.</p>'
    sections.append(f'<details style="margin:6px 0"><summary style="cursor:pointer;background:#04508b;color:white;border-radius:7px;padding:10px;font-weight:bold">{label}</summary>{table}</details>')
block = f'<section style="{style}"><strong>Walk4NF {year} · All-walk standings</strong>{"".join(sections)}<small>{stamp}</small></section>'
(out/"index.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Walk4NF standings</title>'+block+'</html>')
(out/"static-block.txt").write_text(block)
base = os.environ.get("PAGES_URL","").rstrip("/")
if base:
    url = escape(base+"/",quote=True)
    (out/"embed.txt").write_text(f'<iframe title="Walk4NF team and fundraiser standings" src="{url}" loading="lazy" style="width:100%;height:320px;border:0"></iframe>\n<p><a href="{url}" target="_blank" rel="noopener">Open full Walk4NF standings</a></p>')
