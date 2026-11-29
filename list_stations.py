#!/usr/bin/env python3
"""
List nearby Weather Underground PWS stations.

Derives the search centre from the configured STATION_ID's coordinates and
queries the Weather Underground Location Service (/v3/location/near) for the
nearest Personal Weather Stations, printing them as a console table.
"""

import sys
import requests

from datetime import datetime, timedelta, timezone

from weather_scraper import load_config, API_URL


CURRENT_URL = "https://api.weather.com/v2/pws/observations/current"
LOCATION_NEAR_URL = "https://api.weather.com/v3/location/near"


def _api_get(url, params):
    """Perform a GET request against the Weather Underground API.

    Returns the parsed JSON body, or exits with an error on failure.
    """
    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data: {e}", file=sys.stderr)
        sys.exit(1)


def get_station_coordinates(station_id, api_key):
    """Resolve the coordinates of the configured station.

    Tries the current-conditions endpoint first. If the station has not
    reported recently ("Data Expired" -> no observations), falls back to the
    daily history endpoint for the last few days, whose observations also carry
    lat/lon. Returns (lat, lon, neighborhood).
    """
    data = _api_get(
        CURRENT_URL,
        {
            'stationId': station_id,
            'format': 'json',
            'units': 'm',
            'apiKey': api_key,
        },
    )
    observations = data.get('observations') or []
    if observations:
        obs = observations[0]
        return obs.get('lat'), obs.get('lon'), obs.get('neighborhood')

    # Fallback: station silent recently, derive coordinates from recent history.
    end = datetime.now()
    start = end - timedelta(days=7)
    data = _api_get(
        API_URL,
        {
            'stationId': station_id,
            'format': 'json',
            'units': 'm',
            'startDate': start.strftime('%Y%m%d'),
            'endDate': end.strftime('%Y%m%d'),
            'numericPrecision': 'decimal',
            'apiKey': api_key,
        },
    )
    observations = data.get('observations') or []
    if observations:
        obs = observations[-1]
        return obs.get('lat'), obs.get('lon'), obs.get('neighborhood')

    print(
        f"Error: could not determine coordinates for station {station_id} "
        "(no current or recent observations).",
        file=sys.stderr,
    )
    sys.exit(1)


def fetch_nearby_stations(lat, lon, api_key):
    """Fetch nearby PWS stations around the given geocode."""
    data = _api_get(
        LOCATION_NEAR_URL,
        {
            'geocode': f'{lat},{lon}',
            'product': 'pws',
            'format': 'json',
            'apiKey': api_key,
        },
    )
    return data.get('location', {})


def _format_update_time(value):
    """Format an update time (Unix epoch seconds or ISO string) for display."""
    if value is None or value == '':
        return '(never)'
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).strftime(
            '%Y-%m-%d %H:%M'
        )
    return str(value)


def print_station_table(location, own_station_id):
    """Print the nearby stations as an aligned console table."""
    station_ids = location.get('stationId', [])
    if not station_ids:
        print("No nearby stations found.")
        return

    names = location.get('stationName', [])
    distances = location.get('distanceKm', [])
    qc_status = location.get('qcStatus', [])
    updated = location.get('updateTimeUtc', [])

    rows = []
    for i, station_id in enumerate(station_ids):
        marker = '*' if station_id == own_station_id else ''
        name = names[i] if i < len(names) and names[i] else ''
        dist = distances[i] if i < len(distances) and distances[i] is not None else ''
        qc = qc_status[i] if i < len(qc_status) and qc_status[i] is not None else ''
        last = _format_update_time(updated[i] if i < len(updated) else None)
        dist_str = f'{dist:.1f}' if isinstance(dist, (int, float)) else str(dist)
        rows.append([marker, station_id, name, dist_str, str(qc), str(last)])

    headers = ['', 'Station ID', 'Name', 'Dist (km)', 'QC', 'Last update (UTC)']
    widths = [
        max(len(headers[c]), max(len(row[c]) for row in rows))
        for c in range(len(headers))
    ]

    def fmt(cols):
        return '  '.join(col.ljust(widths[c]) for c, col in enumerate(cols))

    print(fmt(headers))
    print('  '.join('-' * w for w in widths))
    for row in rows:
        print(fmt(row))

    print("\n* = your configured station")


def main():
    api_key, station_id = load_config()
    if not api_key or not station_id:
        print(
            "Error: API_KEY and STATION_ID must be configured "
            "(see ~/.config/wu-download.conf or WU_API_KEY / WU_STATION_ID).",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Resolving coordinates for station {station_id} ...")
    lat, lon, neighborhood = get_station_coordinates(station_id, api_key)

    where = f" ({neighborhood})" if neighborhood else ""
    print(f"Searching for PWS stations near {lat}, {lon}{where}\n")

    location = fetch_nearby_stations(lat, lon, api_key)
    print_station_table(location, station_id)


if __name__ == "__main__":
    main()
