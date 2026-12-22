# India Metro Fuel Price API

Daily petrol and diesel prices for Delhi, Mumbai, Chennai and Kolkata, from 16 June 2017 to today, served as JSON.

![Petrol and diesel prices in the four metros on 22 December 2026, beside a line chart of Delhi prices since June 2017](docs/price-board.svg)

<sub>Drawn from <code>data/fuel_prices.csv</code> on 22 December 2026. The picture is a snapshot; the API serves the current data.</sub>

## What it does

India's fuel prices are published as a long PDF table. This project turns that PDF into a clean dataset and puts a small REST API in front of it, so you can feed a chart, a dashboard, a spreadsheet or a notebook without parsing anything yourself.

| You want to | Use |
| --- | --- |
| Get the exact price for each day | [`/ts/raw`](#daily-prices) |
| Draw a smooth trend line | [`/ts/ma`](#moving-average) |
| Find days when the price jumped or dropped | [`/ts/anomaly`](#unusual-price-changes) |
| Check which dates are available | `/` |

This repository is the API and its data. It has no dashboard screen of its own, but the server includes an interactive page at `/docs` where you can try every request in the browser.

## Run it

You need Python 3.12 or newer and [Poetry](https://python-poetry.org/docs/#installation).

```bash
git clone https://github.com/Priyanshu-Iron/metro-fuel-price-api.git
cd metro-fuel-price-api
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
| `window` | `7d` | How many recent days to compare against |
| `z` | `2.5` | How unusual a price must be before it is flagged |

```bash
curl "http://localhost:8000/ts/anomaly?city=Delhi&product=Petrol&window=14d&from=2026-05-01&to=2026-05-31"
```

One day in that month is flagged, when petrol rose by ₹3:

```json
{ "date": "2026-05-15", "price": 97.77, "z": 3.47, "isAnomaly": true }
```

> [!IMPORTANT]
> Set `window` to `14d` or longer, or lower `z` to `2`. With both defaults nothing is ever flagged, because a 7-day window cannot produce a score above 2.27.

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
3. If prices were added or changed, the action commits the new `data/fuel_prices.csv`.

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
| `data/fuel_prices.csv` | Every price, as `Date,City,Product,Price` |
| `metro-fuel-prices-api.yaml` | OpenAPI spec, for Postman or Swagger Editor |
| `.github/workflows/update-data.yml` | The daily refresh |
| `Dockerfile` | Container build |

## License

[MIT](LICENSE)
