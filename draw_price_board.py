"""
Redraw docs/price-board.svg, the image in the README, from data/fuel_prices.csv.

The output depends only on the CSV, so it changes only when the prices do.

Usage:
    python draw_price_board.py
"""

import csv
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA_PATH = ROOT / "data" / "fuel_prices.csv"
OUTPUT_PATH = ROOT / "docs" / "price-board.svg"

CITIES = ["Delhi", "Mumbai", "Chennai", "Kolkata"]
CHART_CITY = "Delhi"

NAVY, INK, MUTED, GRID = "#12305f", "#13294b", "#52627a", "#e3e8ef"
ON_NAVY, RULE = "#c5d3ea", "#34548a"
LINE_COLORS = {"Petrol": "#eb6834", "Diesel": "#2a78d6"}
KEY_COLORS = {"Petrol": "#eb6834", "Diesel": "#6da7ec"}  # lighter blue for the navy panel
FONT = "'Avenir Next','Segoe UI',Ubuntu,'Helvetica Neue',sans-serif"

# Chart area, in SVG units
LEFT, RIGHT, TOP, BOTTOM = 490, 1090, 118, 456


def load_prices() -> dict[tuple[str, str], list[tuple[date, float]]]:
    series = defaultdict(list)
    with DATA_PATH.open() as f:
        for row in csv.DictReader(f):
            point = (date.fromisoformat(row["Date"]), float(row["Price"]))
            series[row["City"], row["Product"]].append(point)
    for points in series.values():
        points.sort()
    return series


def text(x, y, content, size=14, fill=INK, weight=400, anchor="start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{content}</text>'
    )


def draw_board(series, day: str) -> list[str]:
    """Latest price of each fuel in each city"""
    out = [
        f'<path d="M14 0H420V520H14A14 14 0 0 1 0 506V14A14 14 0 0 1 14 0Z" fill="{NAVY}"/>',
        text(36, 54, "Metro fuel prices", 26, "#fff", 600),
        text(36, 80, f"₹ per litre, {day}", 15, ON_NAVY),
    ]
    for product, right in (("Petrol", 272), ("Diesel", 384)):
        out.append(
            f'<rect x="{right - 58}" y="117" width="10" height="10" rx="2" '
            f'fill="{KEY_COLORS[product]}"/>'
        )
        out.append(text(right, 128, product, 15, ON_NAVY, 500, "end"))
    for i, city in enumerate(CITIES):
        y = 186 + i * 84
        out.append(f'<path d="M36 {y - 42}H384" stroke="{RULE}"/>')
        out.append(text(36, y + 6, city, 20, "#fff", 500))
        for product, right in (("Petrol", 272), ("Diesel", 384)):
            price = series[city, product][-1][1]
            out.append(text(right, y + 8, f"{price:.2f}", 29, "#fff", 600, "end"))
    return out


def draw_chart(series) -> list[str]:
    """Full price history for one city"""
    lines = {product: series[CHART_CITY, product] for product in LINE_COLORS}
    first, last = lines["Petrol"][0][0], lines["Petrol"][-1][0]
    prices = [price for points in lines.values() for _, price in points]
    low = math.floor(min(prices) / 10) * 10
    high = max(prices) + 5  # headroom for the peak label

    def x(day: date) -> float:
        return LEFT + (day - first).days / (last - first).days * (RIGHT - LEFT)

    def y(price: float) -> float:
        return BOTTOM - (price - low) / (high - low) * (BOTTOM - TOP)

    out = [
        text(456, 54, f"{CHART_CITY}, every day since {first:%B %Y}", 22, INK, 600),
        text(456, 80, "Retail price, ₹ per litre", 15, MUTED),
    ]
    for value in range(low, int(high) + 1, 10):
        out.append(f'<path d="M{LEFT} {y(value):.1f}H{RIGHT}" stroke="{GRID}"/>')
        out.append(text(LEFT - 10, y(value) + 5, value, 13, MUTED, anchor="end"))
    for year in range(first.year + 1, last.year + 1, 2):
        out.append(text(x(date(year, 1, 1)), BOTTOM + 26, year, 13, MUTED, anchor="middle"))

    # Keep the two end labels readable if the prices ever converge
    ends = {product: y(points[-1][1]) for product, points in lines.items()}
    label_y = dict(ends)
    upper, lower = sorted(ends, key=ends.get)
    overlap = 18 - (ends[lower] - ends[upper])
    if overlap > 0:
        label_y[upper] -= overlap / 2
        label_y[lower] += overlap / 2

    for product, points in lines.items():
        previous = points[0][1]
        path = f"M{LEFT} {y(previous):.1f}"
        for day, price in points[1:]:
            if price != previous:
                path += f"H{x(day):.1f}V{y(price):.1f}"
                previous = price
        color = LINE_COLORS[product]
        out.append(
            f'<path d="{path}H{RIGHT}" fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-linejoin="round"/>'
        )
        out.append(
            f'<circle cx="{RIGHT}" cy="{ends[product]:.1f}" r="5" fill="{color}" '
            f'stroke="#fff" stroke-width="2"/>'
        )
        label = f"{product} {previous:.2f}"
        out.append(text(RIGHT + 12, label_y[product] + 5, label, 14, INK, 600))

    peak_day, peak = max(lines["Petrol"], key=lambda point: point[1])
    peak_x = min(max(x(peak_day), LEFT + 90), RIGHT - 90)
    label = f"Petrol peak {peak:.2f}, {peak_day:%b %Y}"
    out.append(text(peak_x, y(peak) - 10, label, 13, anchor="middle"))
    out.append(text(456, 503, "Source: PPAC, Indian Oil retail prices", 13, MUTED))
    return out


def main() -> None:
    series = load_prices()
    last = series[CHART_CITY, "Petrol"][-1][0]
    day = f"{last.day} {last:%b %Y}"
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 520" '
        f'font-family="{FONT}" role="img" aria-labelledby="t d">',
        f'<title id="t">Metro fuel prices on {day}</title>',
        f'<desc id="d">Latest petrol and diesel prices in {", ".join(CITIES)}, '
        f"beside a line chart of {CHART_CITY} prices over time.</desc>",
        '<rect width="1200" height="520" rx="14" fill="#fff"/>',
        *draw_board(series, day),
        *draw_chart(series),
        "</svg>",
    ]
    OUTPUT_PATH.parent.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text("\n".join(svg) + "\n", encoding="utf-8")
    print(f"Drew {OUTPUT_PATH.relative_to(ROOT)} with prices for {day}")


if __name__ == "__main__":
    main()
