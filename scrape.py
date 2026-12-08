"""Read the accessible standings provided by the public event search interface."""
from urllib.parse import urljoin, urlsplit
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
    if sort.locator("option:checked").inner_text().strip() != "Most raised":
        sort.select_option(label="Most raised")
    kind = "team" if category == "Teams" else "fundraiser"
    cards = page.locator(f'.p2p-search_result-supporter[data-type="{kind}"]:visible')
    cards.first.locator(".p2p-search_supporter-raised").wait_for(state="visible", timeout=45000)
    records = []
    for card in cards.all():
        name = card.locator(".p2p-search_supporter-name").inner_text().strip()
        raised = card.locator(".p2p-search_supporter-raised").inner_text()
        match = re.search(r"\$\s*([\d,]+(?:\.\d+)?)\s*raised\b", raised, re.I)
        if not name or not match:
            raise ValueError(f"Unreadable {category} card at {url}: {name!r}, {raised!r}")
        href = card.locator(".p2p-search_supporter-name").get_attribute("href") or ""
        address = urlsplit(urljoin(url, href))
        if address.hostname != urlsplit(url).hostname or not re.fullmatch(f"/{kind}/[0-9]+/?", address.path):
            raise ValueError(f"Unexpected {category} profile for {name}: {href}")
        records.append((name, Decimal(match[1].replace(",", "")), "https://" + address.hostname + address.path))
    if not records:
        raise ValueError(f"No visible {category} cards at {url}")
    if any(a[1] < b[1] for a, b in zip(records, records[1:])):
        raise ValueError(f"Unexpected order at {url} ({category}): {records}")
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
                board.extend((name, city, amount, profile) for name, amount, profile in records if amount>0)
        browser.close()
    return boards
