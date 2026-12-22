"""
Build the public website into _site/ from data/fuel_prices.csv and site/.

Every page is plain HTML with the prices already in it, so search engines and
visitors without JavaScript see them. JavaScript only adds the chart and the
"how many litres" calculator.

Usage:
    python build_site.py
    python -m http.server --directory _site
"""

import json
import shutil
from datetime import date
from pathlib import Path

from draw_price_board import CITIES, DATA_PATH, load_prices

ROOT = Path(__file__).parent
SOURCE = ROOT / "site"
OUTPUT = ROOT / "_site"

REPO_URL = "https://github.com/Priyanshu-Iron/india-metro-fuel-price-api"
SITE_URL = "https://priyanshu-iron.github.io/india-metro-fuel-price-api/"
SITE_NAME = "India Metro Fuel Prices"
AUTHOR = "Priyanshu Kumar Singh"
AUTHOR_URL = "https://priyanshu-iron.github.io/"
PPAC_URL = (
    "https://ppac.gov.in/retail-selling-price-rsp-of-petrol-diesel-and-domestic-lpg/"
    "rsp-of-petrol-and-diesel-in-metro-cities-since-16-6-2017"
)
PRODUCTS = ["Petrol", "Diesel"]
FONT_URL = "https://fonts.googleapis.com/css2?family=Anek+Latin:wdth,wght@75..125,400..700&display=swap"


def show(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def change_points(points):
    """Only the first day and the days on which the price moved"""
    return [p for i, p in enumerate(points) if i == 0 or p[1] != points[i - 1][1]]


def last_change_text(points) -> str:
    changes = change_points(points)
    if len(changes) < 2:
        return "has not changed"
    (day, price), previous = changes[-1], changes[-2][1]
    direction = "rose" if price > previous else "fell"
    return f"last {direction} by ₹{abs(price - previous):.2f} on {show(day)}"


def recent_changes(series, city, limit=12):
    """Latest days on which either fuel changed, newest first"""
    moves = {}
    for product in PRODUCTS:
        points = change_points(series[city, product])
        for (_, before), (day, price) in zip(points, points[1:]):
            moves.setdefault(day, {})[product] = (price, price - before)
    prices = {product: dict(series[city, product]) for product in PRODUCTS}
    rows = ""
    for day in sorted(moves, reverse=True)[:limit]:
        cells = ""
        for product in PRODUCTS:
            price, delta = moves[day].get(product, (prices[product][day], 0))
            note = f"{'+' if delta > 0 else '−'}{abs(delta):.2f}" if delta else "no change"
            cells += f'<td>{price:.2f}<span class="delta">{note}</span></td>'
        rows += f'<tr><th scope="row"><time datetime="{day}">{show(day)}</time></th>{cells}</tr>'
    return (
        '<div class="scroll"><table class="data"><thead><tr><th scope="col">Date</th>'
        '<th scope="col">Petrol</th><th scope="col">Diesel</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def yearly_table(series, city):
    rows = ""
    last = series[city, "Petrol"][-1][0]
    for year in range(last.year, series[city, "Petrol"][0][0].year - 1, -1):
        cells = ""
        for product in PRODUCTS:
            prices = [price for day, price in series[city, product] if day.year == year]
            cells += f"<td>{sum(prices) / len(prices):.2f}</td><td>{max(prices):.2f}</td>"
        rows += f'<tr><th scope="row">{year}</th>{cells}</tr>'
    return (
        '<div class="scroll"><table class="data"><thead><tr><th scope="col">Year</th>'
        '<th scope="col">Petrol average</th><th scope="col">Highest</th>'
        '<th scope="col">Diesel average</th><th scope="col">Highest</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def monthly_table(series, city, limit=12):
    """Average price in each of the latest months, newest first"""
    months = {}
    for product in PRODUCTS:
        for day, price in series[city, product]:
            months.setdefault((day.year, day.month), {}).setdefault(product, []).append(price)
    rows = ""
    for year, month in sorted(months, reverse=True)[:limit]:
        prices = [months[year, month].get(product) for product in PRODUCTS]
        cells = "".join(f"<td>{sum(p) / len(p):.2f}</td>" if p else "<td>–</td>" for p in prices)
        rows += f'<tr><th scope="row">{date(year, month, 1):%B %Y}</th>{cells}</tr>'
    return (
        '<div class="scroll"><table class="data"><thead><tr><th scope="col">Month</th>'
        '<th scope="col">Petrol</th><th scope="col">Diesel</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def price_board(series, cities, root, link=True):
    rows = ""
    for city in cities:
        changed = max(change_points(series[city, product])[-1][0] for product in PRODUCTS)
        name = f'<a href="{root}{city.lower()}/">{city}</a>' if link else city
        cells = "".join(f"<td>{series[city, product][-1][1]:.2f}</td>" for product in PRODUCTS)
        rows += (
            f'<tr><th scope="row">{name}<span class="since">Same since {show(changed)}</span></th>'
            f"{cells}</tr>"
        )
    return (
        '<table class="prices"><thead><tr><th scope="col">₹ per litre</th>'
        '<th scope="col"><span class="key petrol">Petrol</span></th>'
        '<th scope="col"><span class="key diesel">Diesel</span></th></tr></thead>'
        f"<tbody>{rows}</tbody></table>"
    )


def pump(series, cities):
    cells = ""
    for city in cities:
        petrol, diesel = (series[city, product][-1][1] for product in PRODUCTS)
        cells += (
            f'<div><dt>{city}</dt><dd data-petrol="{petrol}" data-diesel="{diesel}">'
            f"{500 / petrol:.2f}<small> litres</small></dd></div>"
        )
    return f"""<section class="pump" aria-label="Fuel calculator"><div class="wrap">
<div class="ask"><label for="amount">₹</label><input id="amount" type="number" inputmode="decimal" min="0" step="50" value="500" aria-label="Amount in rupees">
<label for="fuel">of</label><select id="fuel"><option value="petrol">petrol</option><option value="diesel">diesel</option></select> gets you</div>
<dl class="litres" aria-live="polite">{cells}</dl>
</div></section>"""


def chart(start, root, cities=()):
    city_buttons = ""
    if cities:
        buttons = "".join(
            f'<button type="button" data-city="{city}" aria-pressed="{str(city == start).lower()}">{city}</button>'
            for city in cities
        )
        city_buttons = f'<div class="choices" role="group" aria-label="City">{buttons}</div>'
    ranges = "".join(
        f'<button type="button" data-years="{years}" aria-pressed="{str(years == 0).lower()}">{label}</button>'
        for years, label in ((1, "1 year"), (5, "5 years"), (0, "Since 2017"))
    )
    return f"""<div class="bar">{city_buttons}<div class="choices" role="group" aria-label="Period">{ranges}</div>
<div class="legend"><span class="key petrol">Petrol</span><span class="key diesel">Diesel</span></div></div>
<figure class="chart" data-start="{start}" data-root="{root}"><noscript>Turn on JavaScript to see the chart. The table below has the same prices.</noscript></figure>"""


def page(*, path, root, title, description, body, structured, updated, current=None):
    url = SITE_URL + path
    links = "".join(
        f'<a href="{root}{city.lower()}/"{" aria-current=page" if city == current else ""}>{city}</a>'
        for city in CITIES
    )
    data = json.dumps(structured, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="author" content="{AUTHOR}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#12305f">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:locale" content="en_IN">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}social-card.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{SITE_NAME}: daily petrol and diesel prices since 2017">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONT_URL}">
<link rel="stylesheet" href="{root}style.css">
<script type="application/ld+json">{data}</script>
<script src="{root}app.js" type="module"></script>
</head>
<body>
{body.replace("<!--nav-->", f'<header class="wrap top"><a class="name" href="{root}./">{SITE_NAME}</a>{links}<a href="{REPO_URL}">GitHub</a></header>')}
<footer><div class="wrap">
<p>Prices for <time datetime="{updated}">{show(updated)}</time>. Source: <a href="{PPAC_URL}">Petroleum Planning &amp; Analysis Cell</a>, Indian Oil retail prices. Other brands and individual pumps can differ slightly.</p>
<p>An independent open-source project, not a government or Indian Oil website. Made by <a href="{AUTHOR_URL}">{AUTHOR}</a>. <a href="{REPO_URL}">View the code on GitHub</a>.</p>
</div></footer>
</body>
</html>
"""


def home(series, updated):
    dataset = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": "Daily petrol and diesel prices in Indian metro cities",
        "description": "Daily retail selling prices of petrol and diesel, in rupees per litre, "
        "for Delhi, Mumbai, Chennai and Kolkata since 16 June 2017.",
        "url": SITE_URL,
        "sameAs": REPO_URL,
        "isAccessibleForFree": True,
        "creator": {"@type": "Person", "name": AUTHOR, "url": AUTHOR_URL, "sameAs": "https://github.com/Priyanshu-Iron"},
        "isBasedOn": PPAC_URL,
        "keywords": ["petrol price", "diesel price", "fuel price history", "India", *CITIES],
        "temporalCoverage": f"{series['Delhi', 'Petrol'][0][0]}/{updated}",
        "dateModified": str(updated),
        "spatialCoverage": [{"@type": "Place", "name": f"{city}, India"} for city in CITIES],
        "variableMeasured": ["Petrol price (INR per litre)", "Diesel price (INR per litre)"],
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE_URL + "data/fuel_prices.csv"},
            {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE_URL + "data/latest.json"},
        ],
    }
    ranked = sorted(CITIES, key=lambda city: series[city, "Petrol"][-1][1])
    cheap, dear = ranked[0], ranked[-1]
    gap = series[dear, "Petrol"][-1][1] - series[cheap, "Petrol"][-1][1]
    body = f"""<div class="board"><!--nav-->
<div class="wrap hero"><div><h1>Petrol and diesel prices today in India’s four big metros</h1>
<p class="lede">Prices for <time datetime="{updated}">{show(updated)}</time>. Petrol costs ₹{gap:.2f} a litre more in {dear} than in {cheap}.</p></div>
{price_board(series, CITIES, "")}</div></div>
<main>
{pump(series, CITIES)}
<section><div class="wrap"><h2>How prices have moved</h2>
<p>India moved to daily fuel pricing on 16 June 2017. Every day since then is here.</p>
{chart("Delhi", "", CITIES)}</div></section>
<section><div class="wrap pair">
<div><h2>Latest changes in Delhi</h2>{recent_changes(series, "Delhi", 8)}
<p>See the same for {", ".join(f'<a href="{city.lower()}/">{city}</a>' for city in CITIES[1:])}.</p></div>
<div class="stack"><h2>Use the data in your project</h2>
<p>The prices are free to download, with no key or sign-up. The files are rebuilt whenever new prices arrive.</p>
<pre><code>curl {SITE_URL}data/latest.json</code></pre>
<p><a href="data/latest.json">Latest prices (JSON)</a><br><a href="data/fuel_prices.csv">Every daily price since 2017 (CSV)</a><br>{"<br>".join(f'<a href="data/{city.lower()}.json">{city} price changes (JSON)</a>' for city in CITIES)}</p>
<p>Need date filters, moving averages or unusual-price detection? <a href="{REPO_URL}#run-it">Run the full API yourself</a>. If it helps you, a star on GitHub helps others find it.</p></div>
</div></section>
<section><div class="wrap stack"><h2>About these prices</h2>
<h3>Why does each city pay a different price?</h3><p>States charge their own tax on fuel, and the cost of transporting it also varies. The base price is similar everywhere.</p>
<h3>How often is this page updated?</h3><p>An automatic job checks the official figures once a day and publishes any new prices, usually by the evening. The date at the top tells you which day you are looking at.</p>
<h3>Where do the figures come from?</h3><p>The <a href="{PPAC_URL}">Petroleum Planning &amp; Analysis Cell</a>, part of the Ministry of Petroleum &amp; Natural Gas, publishes Indian Oil’s retail prices for these four cities.</p>
</div></section>
</main>"""
    return page(
        path="", root="", updated=updated, body=body, structured=dataset,
        title="Petrol and diesel price today in Delhi, Mumbai, Chennai, Kolkata",
        description=f"Petrol and diesel prices for {show(updated)}: "
        + ", ".join(f"{city} ₹{series[city, 'Petrol'][-1][1]:.2f}" for city in CITIES)
        + " for petrol. Charts since 2017 and free data.",
    )


def city_page(series, city, updated):
    petrol, diesel = (series[city, product] for product in PRODUCTS)
    slug = city.lower()
    peak_day, peak = max(petrol, key=lambda p: p[1])
    others = [other for other in CITIES if other != city]
    structured = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL},
            {"@type": "ListItem", "position": 2, "name": city, "item": f"{SITE_URL}{slug}/"},
        ],
    }
    body = f"""<div class="board"><!--nav-->
<div class="wrap hero"><div><h1>Petrol and diesel price in {city} today</h1>
<p class="lede">Prices for <time datetime="{updated}">{show(updated)}</time>. Petrol {last_change_text(petrol)}. Diesel {last_change_text(diesel)}.</p></div>
{price_board(series, [city], "../", link=False)}</div></div>
<main>
{pump(series, [city])}
<section><div class="wrap"><h2>{city} fuel prices since 2017</h2>
<p>Petrol in {city} was at its most expensive on {show(peak_day)}, at ₹{peak:.2f} a litre.</p>
{chart(city, "../")}</div></section>
<section><div class="wrap pair">
<div><h2>Latest price changes</h2>{recent_changes(series, city)}</div>
<div><h2>Year by year</h2>{yearly_table(series, city)}
<p>₹ per litre. {petrol[0][0].year} starts in June, and {updated.year} runs to {show(updated)}.</p></div>
</div></section>
<section><div class="wrap pair">
<div><h2>Month by month</h2>{monthly_table(series, city)}
<p>Average for each month, in ₹ per litre. {updated:%B} runs to {show(updated)}.</p></div>
<div class="stack"><h2>Compare with other metros</h2>
<div class="scroll"><table class="data"><thead><tr><th scope="col">City</th><th scope="col">Petrol</th><th scope="col">Diesel</th></tr></thead><tbody>
{"".join(f'<tr><th scope="row"><a href="../{o.lower()}/">{o}</a></th>' + "".join(f"<td>{series[o, p][-1][1]:.2f}</td>" for p in PRODUCTS) + "</tr>" for o in others)}
</tbody></table></div>
<p>Download the <a href="../data/{slug}.json">{city} price changes (JSON)</a> or <a href="../data/fuel_prices.csv">every price for all four cities (CSV)</a>.</p></div></div></section>
</main>"""
    return page(
        path=f"{slug}/", root="../", updated=updated, body=body, structured=structured, current=city,
        title=f"Petrol price in {city} today: ₹{petrol[-1][1]:.2f}, diesel ₹{diesel[-1][1]:.2f}",
        description=f"Petrol in {city} costs ₹{petrol[-1][1]:.2f} a litre and diesel ₹{diesel[-1][1]:.2f} "
        f"on {show(updated)}. See recent changes, yearly averages and a chart since 2017.",
    )


def write(path: str, content: str) -> None:
    target = OUTPUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def main() -> None:
    series = load_prices()
    updated = series["Delhi", "Petrol"][-1][0]

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(SOURCE, OUTPUT)
    (OUTPUT / "data").mkdir()
    shutil.copy(DATA_PATH, OUTPUT / "data" / DATA_PATH.name)

    write("index.html", home(series, updated))
    latest = {"date": str(updated), "unit": "INR/L", "prices": {}}
    for city in CITIES:
        write(f"{city.lower()}/index.html", city_page(series, city, updated))
        history = {"city": city, "unit": "INR/L", "from": str(series[city, "Petrol"][0][0]), "to": str(updated)}
        latest["prices"][city] = {}
        for product in PRODUCTS:
            points = series[city, product]
            history[product.lower()] = [[str(day), price] for day, price in change_points(points)]
            latest["prices"][city][product.lower()] = points[-1][1]
        write(f"data/{city.lower()}.json", json.dumps(history, separators=(",", ":")))
    write("data/latest.json", json.dumps(latest, indent=2) + "\n")

    pages = [""] + [f"{city.lower()}/" for city in CITIES]
    entries = "".join(f"<url><loc>{SITE_URL}{p}</loc><lastmod>{updated}</lastmod></url>" for p in pages)
    write(
        "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>\n',
    )
    print(f"Built {len(pages)} pages in {OUTPUT.name}/ with prices for {show(updated)}")


if __name__ == "__main__":
    main()
