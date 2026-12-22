# India Metro Fuel Price API

**[See today's prices on the website](https://priyanshu-iron.github.io/india-metro-fuel-price-api/)**

Daily petrol and diesel prices for Delhi, Mumbai, Chennai and Kolkata, from 16 June 2017 to today, served as JSON.

![Latest petrol and diesel prices in the four metros, beside a line chart of Delhi prices since June 2017](docs/price-board.svg)

<sub>Redrawn from <code>data/fuel_prices.csv</code> whenever the daily update finds new prices.</sub>

## What it does

India's fuel prices are published as a long PDF table. This project turns that PDF into a clean dataset and puts a small REST API in front of it, so you can feed a chart, a dashboard, a spreadsheet or a notebook without parsing anything yourself.

| You want to | Use |
| --- | --- |
| Get the exact price for each day | [`/ts/raw`](#daily-prices) |
| Draw a smooth trend line | [`/ts/ma`](#moving-average) |
| Find days when the price jumped or dropped | [`/ts/anomaly`](#unusual-price-changes) |
| Check which dates are available | `/` |

Just want to look at prices? The [website](https://priyanshu-iron.github.io/india-metro-fuel-price-api/) has charts, recent changes and a page for each city. The API is for you to run yourself, and includes an interactive page at `/docs` where you can try every request in the browser.

## Get the data without running anything

The website also serves the data as plain files, with no key or sign-up. They are rebuilt whenever new prices arrive.

```bash
curl https://priyanshu-iron.github.io/india-metro-fuel-price-api/data/latest.json
```

| File | Contents |
| --- | --- |
| [`data/latest.json`](https://priyanshu-iron.github.io/india-metro-fuel-price-api/data/latest.json) | Latest petrol and diesel price in each city |
| [`data/delhi.json`](https://priyanshu-iron.github.io/india-metro-fuel-price-api/data/delhi.json), `mumbai.json`, `chennai.json`, `kolkata.json` | The days on which that city's prices changed |
| [`data/fuel_prices.csv`](https://priyanshu-iron.github.io/india-metro-fuel-price-api/data/fuel_prices.csv) | Every daily price since 2017 |

## Run it

You need Python 3.12 or newer and [Poetry](https://python-poetry.org/docs/#installation).

```bash
git clone https://github.com/Priyanshu-Iron/india-metro-fuel-price-api.git
cd india-metro-fuel-price-api
poetry install --no-root
poetry run uvicorn main:app --reload
```

Or use Docker:

```bash
docker build -t fuel-price-api .
docker run -p 8000:8000 fuel-price-api
```

Then open <http://localhost:8000/docs>. The price data is already in the repository, so there is nothing else to download.

## Use the API

The three `/ts` endpoints take the same basic parameters:

| Parameter | Required | Value |
| --- | --- | --- |
| `city` | Yes | `Delhi`, `Mumbai`, `Chennai` or `Kolkata`, capitalised exactly like this |
| `product` | Yes | `Petrol` or `Diesel`, in any case |
| `from` | No | First date to include, `YYYY-MM-DD` |
| `to` | No | Last date to include, `YYYY-MM-DD` |

Prices are in rupees per litre. If nothing matches, including an unknown city, you get an empty list. A badly formatted date or window returns a 400 error that says what to fix.

### Daily prices

`GET /ts/raw` returns one price per day, newest first.

```bash
curl "http://localhost:8000/ts/raw?city=Delhi&product=Petrol&from=2026-05-14&to=2026-05-15"
```

```json
[
  { "date": "2026-05-15", "price": 97.77, "unit": "INR/L" },
  { "date": "2026-05-14", "price": 94.77, "unit": "INR/L" }
]
```

### Moving average

`GET /ts/ma` adds a rolling average, oldest first. Set its length with `window`, in days (`14d`) or weeks (`2w`). The default is `7d`.

```bash
curl "http://localhost:8000/ts/ma?city=Delhi&product=Petrol&from=2026-05-14&to=2026-05-15"
```

```json
[
  { "date": "2026-05-14", "price": 94.77, "ma": 94.77 },
  { "date": "2026-05-15", "price": 97.77, "ma": 96.27 }
]
```

The average only sees dates inside your range, so the first few values cover fewer days. Start `from` earlier if you need a full window.

### Unusual price changes

`GET /ts/anomaly` measures how far each price sits from its recent average, in standard deviations (`z`), and flags those at or above your threshold. Results are oldest first.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `window` | `14d` | How many recent days to compare against |
| `z` | `2.5` | How unusual a price must be before it is flagged |

```bash
curl "http://localhost:8000/ts/anomaly?city=Delhi&product=Petrol&from=2026-05-01&to=2026-05-31"
```

One day in that month is flagged, when petrol rose by ₹3:

```json
{ "date": "2026-05-15", "price": 97.77, "z": 3.47, "isAnomaly": true }
```

> [!NOTE]
> Short windows limit how high `z` can go. A 7-day window never scores above 2.27, so if you use fewer than 9 days, lower `z` below its default too.

### From Python

```python
import pandas as pd

url = "http://localhost:8000/ts/ma?city=Mumbai&product=Diesel&window=14d"
prices = pd.read_json(url)
prices.plot(x="date", y=["price", "ma"])  # needs matplotlib
```

## Where the prices come from

The figures are Indian Oil retail prices published by the [Petroleum Planning & Analysis Cell](https://ppac.gov.in/retail-selling-price-rsp-of-petrol-diesel-and-domestic-lpg/rsp-of-petrol-and-diesel-in-metro-cities-since-16-6-2017) (PPAC), part of the Ministry of Petroleum & Natural Gas.

1. A GitHub Action is scheduled daily at 12:00 IST. GitHub may start it later.
2. `update_data.py` downloads PPAC's latest PDF and reads every row.
3. If prices were added or changed, the action redraws the price board above and commits it with the new `data/fuel_prices.csv`.
4. The website is rebuilt and published.

A running server reloads the CSV when the file changes. To refresh your copy, run `git pull`, or fetch straight from PPAC:

```bash
poetry run python update_data.py
```

If that fails on macOS with `CERTIFICATE_VERIFY_FAILED`, run `Install Certificates.command` from your Python folder in Applications.

## Project files

| File | Purpose |
| --- | --- |
| `main.py` | The API, built with FastAPI and pandas |
| `update_data.py` | Downloads and parses the PPAC PDF |
| `draw_price_board.py` | Draws the price board image in this README |
| `build_site.py`, `site/` | Build the website; run `python build_site.py` to create it in `_site/` |
| `data/fuel_prices.csv` | Every price, as `Date,City,Product,Price` |
| `metro-fuel-prices-api.yaml` | OpenAPI spec, for Postman or Swagger Editor |
| `.github/workflows/update-data.yml` | The daily refresh |
| `.github/workflows/deploy-site.yml` | Publishes the website to GitHub Pages |
| `Dockerfile` | Container build |

## License

[MIT](LICENSE)
