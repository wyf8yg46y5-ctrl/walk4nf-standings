"""Build campaign progress assets; never infer totals from leaderboard rows."""
import re
from decimal import Decimal
from html import escape
from datetime import datetime, timezone
from pathlib import Path

MONEY = r'\$\s*([0-9][0-9,]*(?:\.\d{1,2})?)'
PATTERNS = [
    MONEY + r'\s*(?:USD\s*)?raised\s*(?:of|out of|/)?\s*' + MONEY + r'\s*(?:USD\s*)?goal\b',
    MONEY + r'\s*(?:USD\s*)?(?:raised\s*)?(?:of|out of)\s*(?:our\s*)?' + MONEY + r'\s*(?:USD\s*)?goal\b',
    MONEY + r'\s*(?:raised\s*)?(?:of|out of)\s*(?:our\s*)?' + MONEY + r'\s*(?:fundraising\s*)?goal\b',
    r'\braised\s*:?\s*' + MONEY + r'\s*goal\s*:?\s*' + MONEY,
]

def extract(text):
    text = re.sub(r'\s+', ' ', text).strip()
    pairs = set()
    for pattern in PATTERNS:
        for a,b in re.findall(pattern, text, re.I):
            pairs.add((Decimal(a.replace(',', '')), Decimal(b.replace(',', ''))))
    if len(pairs) != 1:
        raise ValueError(f'Expected one unambiguous raised/goal pair; found {len(pairs)}')
    raised, goal = pairs.pop()
    if raised < 0 or goal <= 0:
        raise ValueError('Invalid campaign amounts')
    return raised, goal

STAGES = [
 (150,'An incredible achievement!','Thank you for going the extra mile.'),
 (125,'Look what we have accomplished!','Our community continues to amaze us.'),
 (110,'Going above and beyond!','Together, we are exceeding expectations.'),
 (100,'WE DID IT!','Let us keep making a difference.'),
 (95,'We are almost there!','Your gift could help us reach our goal.'),
 (90,'The finish line is in sight!','Help us finish strong.'),
 (75,'Our goal is within reach!','Every gift brings us closer.'),
 (60,'Look how far we have come!','Help us keep the momentum going.'),
 (50,'Halfway there!','Let us keep moving forward together.'),
 (40,'Halfway is in sight!','Your gift could help us get there.'),
 (25,'A quarter of the way there!','Together, we are making a difference.'),
 (10,'We are on our way!','Every gift helps build momentum.'),
 (0,'Every journey starts with a step!','Help us get off to a strong start.'),
]

def milestone(pct):
    return next((h,s) for n,h,s in STAGES if pct >= n)

def slugify(city):
    return re.sub(r'[^a-z0-9]+','-',city.lower()).strip('-')

def render(city, year, raised, goal, sample=False):
    pct = raised / goal * 100
    headline, message = milestone(pct)
    # Floor displayed percentages so 99.9% never appears as 100%.
    displayed = int(pct)
    bg, fill = ('#ffffff','linear-gradient(90deg,#149902,#f6ee22)') if pct >= 100 else ('#ffffff','linear-gradient(90deg,#04508b,#149902)')
    stamp = datetime.now(timezone.utc).strftime('%b %d, %Y %H:%M UTC')
    money = lambda n: f'${n:,.2f}' if n % 1 else f'${n:,.0f}'
    remaining = f'{money(goal-raised)} to go' if pct < 100 else 'Goal achieved!'
    label = 'DEMO DATA · ' if sample else ''
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Walk4NF {escape(city)} progress</title><style>
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.25 Arial,sans-serif}}main{{background:{bg};color:#04508b;border:1px solid #c1d2e2;border-radius:10px;padding:12px 16px;max-width:620px}}.eyebrow{{font-size:12px;letter-spacing:.7px;font-weight:bold}}h1{{font-size:20px;margin:4px 0 8px}}.top{{display:flex;align-items:center;justify-content:space-between;gap:12px}}.percent{{font-size:30px;font-weight:800;color:#147d0b;white-space:nowrap}}.track{{background:#c1d2e2;height:13px;border-radius:20px;overflow:hidden}}.fill{{background:{fill};height:100%;width:{min(pct,100):.3f}%}}.bottom{{display:flex;justify-content:space-between;gap:8px;margin-top:7px;font-size:14px}}footer{{margin-top:6px;font-size:10px;color:#506779}}
</style><main><div class="top"><div><div class="eyebrow">{label}WALK4NF {escape(city.upper())} · {year}</div><h1>{headline}</h1></div><div class="percent">{displayed}%</div></div><div class="track" role="progressbar" aria-label="Fundraising progress" aria-valuenow="{min(displayed,100)}" aria-valuemin="0" aria-valuemax="100"><div class="fill"></div></div><div class="bottom"><strong>{money(raised)} raised</strong><span>{money(goal)} goal</span></div><footer>Updated {stamp}</footer></main></html>'''

def embed(base, slug, city):
    url = escape(base.rstrip('/')+'/progress/'+slug, quote=True)
    return f'''<section style="max-width:620px;margin:6px auto;font:16px/1.45 Arial,sans-serif;color:#18384e">
<img src="{url}.png" alt="Walk4NF {escape(city)} fundraising progress and milestone" style="display:block;width:100%;height:auto;border-radius:12px">
<p style="margin:5px 0;font-size:13px"><a href="{url}.html">View fundraising progress as text</a></p>
<div style="border-left:4px solid #149902;padding:6px 10px;background:#ffffff;border-radius:6px;margin-top:4px"><strong style="color:#04508b">Your impact could go even further!</strong><p style="margin:5px 0 0">Check with your employer about matching gifts and grants for volunteer time. Your impact could grow at no additional cost to you.</p></div></section>'''

def build_progress(config, out, base):
    from playwright.sync_api import sync_playwright
    target = Path(out)/'progress'
    target.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel='chromium')
        source = browser.new_page()
        art = browser.new_page(viewport={'width':620,'height':720},device_scale_factor=2)
        for city, search_url in config['campaigns'].items():
            slug = slugify(city)
            url = search_url.split('?',1)[0].rstrip('/').removesuffix('/search')
            try:
                response = source.goto(url,wait_until='domcontentloaded',timeout=60000)
                if not response or response.status >= 400:
                    raise ValueError('Campaign page HTTP error')
                # Allow client-rendered campaign totals to appear.
                for attempt in range(12):
                    try:
                        raised, goal = extract(source.locator('body').inner_text(timeout=10000))
                        break
                    except ValueError:
                        if attempt == 11:
                            print(f'Progress diagnostic {city}: URL={source.url} title={source.title()}',flush=True)
                            text = source.locator('body').inner_text(timeout=10000)
                            for match in list(re.finditer(r'\$|\bgoal\b|\braised\b',text,re.I))[:30]:
                                print('Metric context:',repr(text[max(0,match.start()-75):match.end()+100]),flush=True)
                            if not re.search(r'\$|\bgoal\b|\braised\b',text,re.I):
                                print('No metric text found; page text:',repr(text[:1500]),flush=True)
                            raise
                        source.wait_for_timeout(1500)
                html = render(city,config['year'],raised,goal)
                print(f'Progress {city}: {raised} / {goal}',flush=True)
            except Exception as error:
                print(f'::warning::Progress {city}: {error}',flush=True)
                # Fresh Pages deployments may not contain prior files: show no fabricated numbers.
                html = f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Walk4NF progress</title><main style="box-sizing:border-box;background:white;color:#04508b;border:1px solid #c1d2e2;padding:12px 16px;border-radius:10px;font:16px Arial,sans-serif"><h2 style="font-size:17px;margin:0 0 4px">Walk4NF {escape(city)}</h2><p style="margin:0;font-size:14px">Every gift brings us one step closer!</p></main></html>'
            art.set_content(html,wait_until='load')
            art.locator('main').screenshot(path=str(target/f'{slug}.png'))
            (target/f'{slug}.html').write_text(html,encoding='utf-8')
            if base:
                (target/f'{slug}-embed.txt').write_text(embed(base,slug,city),encoding='utf-8')
        browser.close()
