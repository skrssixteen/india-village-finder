#!/usr/bin/env python3
"""Find Indian village details by name or 6-digit PIN code.

Uses two free, no-API-key public endpoints:
- India Post Postal PIN Code API (https://api.postalpincode.in/)
- OpenStreetMap Nominatim API (https://nominatim.openstreetmap.org/)

Zero third-party dependencies required (Python 3.8+ standard library only).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


INDIA_POST_BASE = "https://api.postalpincode.in"
NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "india-village-finder/1.0 (https://github.com/skrssixteen/india-village-finder)"


@dataclass
class PostOfficeRecord:
    name: str
    pincode: str
    block: str = ""
    district: str = ""
    state: str = ""
    division: str = ""
    region: str = ""
    circle: str = ""
    branch_type: str = ""
    delivery_status: str = ""


@dataclass
class GeoRecord:
    display_name: str
    latitude: str
    longitude: str
    place_type: str = ""
    village: str = ""
    subdistrict: str = ""
    district: str = ""
    state: str = ""
    postcode: str = ""
    osm_url: str = ""
    google_maps_url: str = ""


@dataclass
class VillageSearchResult:
    query: str
    query_type: str
    post_offices: List[PostOfficeRecord] = field(default_factory=list)
    locations: List[GeoRecord] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


def _fetch_json(url: str, timeout: int = 12) -> Any:
    """Perform a GET request and decode JSON response."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def fetch_india_post(
    query: str,
    by_pincode: bool = False,
    state_filter: Optional[str] = None,
    district_filter: Optional[str] = None,
    limit: int = 10,
) -> List[PostOfficeRecord]:
    """Query India Post API by PIN code or post office / village name."""
    endpoint = "pincode" if by_pincode else "postoffice"
    encoded = urllib.parse.quote(query.strip())
    url = f"{INDIA_POST_BASE}/{endpoint}/{encoded}"
    data = _fetch_json(url)

    if not isinstance(data, list) or not data:
        return []

    first = data[0]
    if first.get("Status") != "Success":
        return []

    offices = first.get("PostOffice") or []
    results: List[PostOfficeRecord] = []
    state_q = state_filter.strip().lower() if state_filter else ""
    district_q = district_filter.strip().lower() if district_filter else ""

    for item in offices:
        state_val = item.get("State", "") or ""
        district_val = item.get("District", "") or ""
        if state_q and state_q not in state_val.lower():
            continue
        if district_q and district_q not in district_val.lower():
            continue

        results.append(
            PostOfficeRecord(
                name=item.get("Name", "") or "",
                pincode=item.get("Pincode", "") or "",
                block=item.get("Block", "") or "",
                district=district_val,
                state=state_val,
                division=item.get("Division", "") or "",
                region=item.get("Region", "") or "",
                circle=item.get("Circle", "") or "",
                branch_type=item.get("BranchType", "") or "",
                delivery_status=item.get("DeliveryStatus", "") or "",
            )
        )
        if len(results) >= limit:
            break

    return results


def fetch_nominatim(
    query: str,
    state_filter: Optional[str] = None,
    district_filter: Optional[str] = None,
    limit: int = 5,
) -> List[GeoRecord]:
    """Query OpenStreetMap Nominatim for coordinates and administrative hierarchy."""
    parts = [query.strip()]
    if district_filter:
        parts.append(district_filter.strip())
    if state_filter:
        parts.append(state_filter.strip())
    parts.append("India")

    params = urllib.parse.urlencode(
        {
            "q": ", ".join(parts),
            "format": "jsonv2",
            "addressdetails": 1,
            "countrycodes": "in",
            "limit": limit,
        }
    )
    url = f"{NOMINATIM_SEARCH_URL}?{params}"
    data = _fetch_json(url)

    if not isinstance(data, list):
        return []

    records: List[GeoRecord] = []
    for item in data:
        lat = str(item.get("lat", ""))
        lon = str(item.get("lon", ""))
        addr = item.get("address") or {}
        osm_type = item.get("osm_type", "")
        osm_id = item.get("osm_id", "")
        osm_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_type and osm_id else ""
        maps_url = f"https://www.google.com/maps?q={lat},{lon}" if lat and lon else ""

        records.append(
            GeoRecord(
                display_name=item.get("display_name", "") or "",
                latitude=lat,
                longitude=lon,
                place_type=item.get("type", "") or item.get("category", "") or "",
                village=(
                    addr.get("village")
                    or addr.get("hamlet")
                    or addr.get("town")
                    or addr.get("suburb")
                    or ""
                ),
                subdistrict=addr.get("county") or addr.get("state_district") or "",
                district=addr.get("state_district") or addr.get("county") or "",
                state=addr.get("state") or "",
                postcode=addr.get("postcode") or "",
                osm_url=osm_url,
                google_maps_url=maps_url,
            )
        )

    return records


def find_village(
    query: str,
    by_pincode: bool = False,
    state_filter: Optional[str] = None,
    district_filter: Optional[str] = None,
    limit: int = 10,
    include_geo: bool = True,
) -> VillageSearchResult:
    """Search both India Post and OpenStreetMap for an Indian village or PIN code."""
    cleaned = query.strip()
    if by_pincode and (not cleaned.isdigit() or len(cleaned) != 6):
        raise ValueError(f"Invalid Indian PIN code '{cleaned}'. Expected 6 digits.")

    result = VillageSearchResult(
        query=cleaned,
        query_type="pincode" if by_pincode else "name",
    )

    try:
        result.post_offices = fetch_india_post(
            cleaned,
            by_pincode=by_pincode,
            state_filter=state_filter,
            district_filter=district_filter,
            limit=limit,
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        result.errors.append(f"India Post lookup failed: {exc}")

    if include_geo:
        geo_query = cleaned
        if by_pincode and result.post_offices:
            po = result.post_offices[0]
            geo_query = f"{po.name}, {po.district}, {po.state}"
        try:
            result.locations = fetch_nominatim(
                geo_query,
                state_filter=None if by_pincode else state_filter,
                district_filter=None if by_pincode else district_filter,
                limit=min(limit, 5),
            )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            result.errors.append(f"OpenStreetMap lookup failed: {exc}")

    return result


def format_text_report(result: VillageSearchResult) -> str:
    """Format search results into a readable CLI summary."""
    lines: List[str] = []
    lines.append(f"Search ({result.query_type}): {result.query}")
    lines.append("=" * 60)

    if result.post_offices:
        lines.append(f"\nPostal & Administrative Details ({len(result.post_offices)} found):")
        for idx, po in enumerate(result.post_offices, start=1):
            lines.append(f"  {idx}. {po.name} (PIN: {po.pincode})")
            lines.append(
                f"     Block: {po.block or 'N/A'} | District: {po.district or 'N/A'} | State: {po.state or 'N/A'}"
            )
            lines.append(
                f"     Division: {po.division or 'N/A'} | Region: {po.region or 'N/A'} | Circle: {po.circle or 'N/A'}"
            )
            lines.append(
                f"     Branch: {po.branch_type or 'N/A'} | Delivery: {po.delivery_status or 'N/A'}"
            )
    else:
        lines.append("\nNo matching India Post records found.")

    if result.locations:
        lines.append(f"\nGeographic Coordinates ({len(result.locations)} found):")
        for idx, loc in enumerate(result.locations, start=1):
            lines.append(f"  {idx}. {loc.display_name}")
            lines.append(
                f"     Lat/Lon: {loc.latitude}, {loc.longitude} | Type: {loc.place_type or 'N/A'}"
            )
            if loc.google_maps_url:
                lines.append(f"     Google Maps: {loc.google_maps_url}")
            if loc.osm_url:
                lines.append(f"     OpenStreetMap: {loc.osm_url}")

    if result.errors:
        lines.append("\nWarnings:")
        for err in result.errors:
            lines.append(f"  - {err}")

    return "\n".join(lines)


def export_result(result: VillageSearchResult, output_path: Path) -> None:
    """Export search results to JSON or CSV."""
    suffix = output_path.suffix.lower()
    if suffix == ".json":
        output_path.write_text(
            json.dumps(asdict(result), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    elif suffix == ".csv":
        fieldnames = [
            "name",
            "pincode",
            "block",
            "district",
            "state",
            "division",
            "region",
            "circle",
            "branch_type",
            "delivery_status",
        ]
        with output_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for po in result.post_offices:
                writer.writerow(asdict(po))
    else:
        raise ValueError(f"Unsupported export format '{suffix}'. Use .json or .csv.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find Indian village details by name or 6-digit PIN code."
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("-n", "--name", help="Village, town, or post office name.")
    group.add_argument("-p", "--pin", help="6-digit Indian PIN code.")
    parser.add_argument("-s", "--state", help="Filter results by state name.")
    parser.add_argument("-d", "--district", help="Filter results by district name.")
    parser.add_argument(
        "-l", "--limit", type=int, default=10, help="Maximum post office records to show (default: 10)."
    )
    parser.add_argument(
        "--no-geo", action="store_true", help="Skip OpenStreetMap coordinate lookup."
    )
    parser.add_argument("--json", action="store_true", help="Print output as JSON.")
    parser.add_argument(
        "-o", "--export", type=Path, help="Export results to a .json or .csv file."
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    query: str
    by_pincode = False

    if args.pin:
        query = args.pin
        by_pincode = True
    elif args.name:
        query = args.name
    else:
        raw = input("Enter Indian village name or 6-digit PIN code: ").strip()
        if not raw:
            print("No input provided.", file=sys.stderr)
            return 1
        query = raw
        by_pincode = raw.isdigit() and len(raw) == 6

    try:
        result = find_village(
            query=query,
            by_pincode=by_pincode,
            state_filter=args.state,
            district_filter=args.district,
            limit=args.limit,
            include_geo=not args.no_geo,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
    else:
        print(format_text_report(result))

    if args.export:
        try:
            export_result(result, args.export)
            print(f"\nExported results to {args.export}", file=sys.stderr)
        except ValueError as exc:
            print(f"Export error: {exc}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
