# India Village Finder

A lightweight, zero-dependency Python CLI tool to look up details for any village, town, or post office across India by **name** or **6-digit PIN code**.

## Features

- Search by **village / post office name** or **6-digit PIN code**
- Fetches postal and administrative details via the free **India Post Postal PIN Code API** (block, district, state, division, region, circle, branch type, delivery status)
- Fetches geographic coordinates and map links via **OpenStreetMap Nominatim** (latitude, longitude, OpenStreetMap URL, Google Maps URL)
- Filter results by `--state` and `--district` when multiple villages share a name
- Output as human-readable text or `--json`
- Export results to `.json` or `.csv`
- **No API keys or third-party packages required** (Python 3.8+ standard library only)

## Quick Start

```bash
git clone https://github.com/skrssixteen/india-village-finder.git
cd india-village-finder
python3 village_finder.py --name "Nalanda" --state "Bihar"
```

### Interactive Mode

```bash
python3 village_finder.py
```

### Examples

```bash
# Search by village name with state filter
python3 village_finder.py --name "Nalanda" --state "Bihar"

# Search by 6-digit PIN code
python3 village_finder.py --pin 803111

# Output JSON
python3 village_finder.py --name "Mawlynnong" --state "Meghalaya" --json

# Export results to CSV
python3 village_finder.py --pin 560001 --export bengaluru.csv

# Skip OpenStreetMap lookup (India Post only)
python3 village_finder.py --pin 110001 --no-geo
```

## Running Tests

```bash
python3 -m unittest test_village_finder.py
```

## Notes & Rate Limits

- This tool combines two free community/public endpoints (`api.postalpincode.in` and `nominatim.openstreetmap.org`). Please respect OpenStreetMap Nominatim's usage policy and avoid rapid automated bulk requests.
- For official Local Government Directory (LGD) village codes or Census 2011 demographics, download the official CSV datasets from [lgdirectory.gov.in](https://lgdirectory.gov.in/) or [data.gov.in](https://data.gov.in/).

## License

MIT License — see [LICENSE](LICENSE).
