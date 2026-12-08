"""Read the accessible standings provided by the public event search interface."""
from urllib.parse import urlsplit
import re
from decimal import Decimal
from playwright.sync_api import sync_playwright

def read_list(page, url, category):
    target = url.split("?", 1)[0] + "?type=team"
    print(f"Opening {category} at {target}", flush=True)
    response = page.goto(target, wait_until="domcontentloaded", timeout=60000)
    print(f"HTTP {response.status if response else 'unknown'} at {page.url}", flush=True)
    try:
        if category == "Individuals":
            page.get_by_role("button", name=category, exact=True).click(timeout=45000)
        page.get_by_role("heading", name=category, exact=True).wait_for(timeout=45000)
    except Exception:
        print("Page title:", page.title(), flush=True)
        print("Page text:", page.locator("body").inner_text()[:1000], flush=True)
        raise
    other = "Individuals" if category == "Teams" else "Teams"
    page.get_by_role("heading", name=other, exact=True).wait_for(state="hidden")
    sort = page.get_by_role("combobox")
    sort.select_option(label="Most raised")
    page.get_by_text(re.compile(r"has raised \$")).first.wait_for(state="attached")
    rows = page.get_by_text(re.compile(r"has raised \$.*out of their goal")).all_text_contents()
    records = []
    for line in rows:
        match = re.fullmatch(r"(.+?)\s+has raised\s+\$([\d,]+(?:\.\d+)?)\s+out of their goal.*", " ".join(line.split()))
        if not match:
            raise ValueError(f"Unexpected amount format on {url}: {line}")
        records.append((match[1], Decimal(match[2].replace(",", ""))))
    if not records or any(a[1] < b[1] for a,b in zip(records, records[1:])):
        raise ValueError(f"Could not validate descending {category} standings on {url}")
    more = page.get_by_role("button", name=re.compile("load more|show more|next", re.I))
    if len(records) < 10 and any(button.is_enabled() for button in more.all()):
        raise ValueError(f"Check pagination on {url} before publishing")
    return records[:10]

def collect(campaigns):
    boards = [[], []]
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chromium")
        page = browser.new_page()
        def resource_event(request, detail):
            if request.resource_type in {"document", "script", "fetch", "xhr"}:
                address = urlsplit(request.url)
                print(f"Browser resource: {detail} {address.hostname}{address.path}", flush=True)

        def check_response(response):
            if response.status >= 400:
                resource_event(response.request, response.status)

        page.on("response", check_response)
        page.on("requestfailed", lambda request: resource_event(request, request.failure))
        page.on("pageerror", lambda error: print(f"Browser error: {error.name}: {error.message[:200]}", flush=True))
        for city, url in campaigns.items():
            for board, category in zip(boards, ("Teams","Individuals")):
                records = read_list(page, url, category)
                print(f"{city} / {category}: {len(records)} read; leader {records[0]}")
                board.extend((name, city, amount) for name, amount in records if amount>0)
        browser.close()
    return boards
