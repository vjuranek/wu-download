#!/usr/bin/env python3
"""
Weather Underground Data Scraper (Simple API Version)
Downloads weather data from Weather Underground API and saves to CSV
"""

import calendar
import configparser
import csv
import os
import sys
import requests

from collections import namedtuple
from datetime import date, datetime
from pathlib import Path


DEFAULT_FILE_PREFIX = "weather"

API_URL = "https://api.weather.com/v2/pws/history/daily"
CONFIG_PATH = os.path.join(Path.home(), ".config", "wu-download.conf")
CONFIG_SECTION = "wu-download"

MONTH_ABBRS = [
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
]
MONTH_FULL_NAMES = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
MONTH_NAMES = {}
for _names in (MONTH_ABBRS, MONTH_FULL_NAMES):
    for _number, _name in enumerate(_names, 1):
        MONTH_NAMES[_name.lower()] = _number


def load_config():
    """Load API_KEY and STATION_ID from the config file.

    The config file at $HOME/.config/wu-download.conf takes precedence.
    If it doesn't exist, fall back to the WU_API_KEY / WU_STATION_ID
    environment variables.
    """
    if os.path.exists(CONFIG_PATH):
        parser = configparser.ConfigParser()
        parser.read(CONFIG_PATH)
        section = parser[CONFIG_SECTION]
        return section.get("API_KEY"), section.get("STATION_ID")

    return os.getenv("WU_API_KEY"), os.getenv("WU_STATION_ID")


API_KEY, STATION_ID = load_config()


def parse_month(month):
    """Convert a month given as 1-12 or as an English name into its number.

    Accepts numbers ("4", "04"), three letter abbreviations ("Apr", "apr")
    and full names ("April"). Raises ValueError for anything else.
    """
    month = str(month).strip()

    if month.isdigit():
        number = int(month)
        if 1 <= number <= 12:
            return number
        raise ValueError(f"Month number out of range (1-12): {month}")

    try:
        return MONTH_NAMES[month.lower()]
    except KeyError:
        raise ValueError(f"Unknown month: {month}") from None


def month_date_range(month, year=None):
    """Return (start_date, end_date) in YYYYMMDD format for a whole month.

    'month' is a number 1-12 or an English month name (e.g. "Jan", "January").
    If 'year' is not given, the current year is used, unless that month has
    not started yet, in which case the same month of the previous year is used.
    """
    number = parse_month(month)
    today = date.today()

    if year is None:
        year = today.year
        if number > today.month:
            year -= 1
    else:
        try:
            year = int(year)
        except (TypeError, ValueError):
            raise ValueError(f"Invalid year: {year}") from None

    last_day = calendar.monthrange(year, number)[1]
    start_date = f"{year:04d}{number:02d}01"
    end_date = f"{year:04d}{number:02d}{last_day:02d}"

    return start_date, end_date


class WeatherDataError(Exception):
    """Raised when weather data cannot be downloaded or parsed."""


MonthData = namedtuple('MonthData', 'start_date end_date headers data_rows')


def fetch_weather_data(station_id, start_date, end_date, api_key):
    """Fetch weather data from Weather Underground API.

    Raises WeatherDataError if the request fails.
    """
    params = {
        'stationId': station_id,
        'format': 'json',
        'units': 'm',  # Metric units (Celsius, millimeters, etc.)
        'startDate': start_date,
        'endDate': end_date,
        'numericPrecision': 'decimal',
        'apiKey': api_key,
    }

    try:
        response = requests.get(API_URL, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except ValueError as e:
        raise WeatherDataError(f"Invalid JSON in response: {e}") from e
    except requests.exceptions.RequestException as e:
        raise WeatherDataError(f"Error fetching data: {e}") from e


def parse_weather_data(json_data):
    """Parse JSON weather data into CSV format.

    Raises WeatherDataError if the response contains no observations.
    """
    observations = json_data.get('observations', [])

    if not observations:
        raise WeatherDataError("No observations found in response")

    # Build headers from the first observation
    headers = ['Date']
    data_rows = []

    for obs in observations:
        date = obs.get('obsTimeLocal', '')[:10]  # Extract date part
        row = [date]

        # Temperature
        if 'metric' in obs:
            metric = obs['metric']

            # Temperature High/Avg/Low
            temp_high = metric.get('tempHigh', '')
            temp_avg = metric.get('tempAvg', '')
            temp_low = metric.get('tempLow', '')

            # Dew Point
            dewpt_high = metric.get('dewptHigh', '')
            dewpt_avg = metric.get('dewptAvg', '')
            dewpt_low = metric.get('dewptLow', '')

            # Pressure
            pressure_max = metric.get('pressureMax', '')
            pressure_min = metric.get('pressureMin', '')

            # Precipitation
            precip_total = metric.get('precipTotal', '')

            # Humidity
            humidity_high = obs.get('humidityHigh', '')
            humidity_avg = obs.get('humidityAvg', '')
            humidity_low = obs.get('humidityLow', '')

            # Wind Speed
            wind_speed_high = metric.get('windspeedHigh', '')
            wind_speed_avg = metric.get('windspeedAvg', '')
            wind_speed_low = metric.get('windspeedLow', '')

            # Build the row
            if not data_rows:  # First row, set headers
                headers = [
                    'Date',
                    'Temp High (°C)',
                    'Temp Avg (°C)',
                    'Temp Low (°C)',
                    'Dew Point High (°C)',
                    'Dew Point Avg (°C)',
                    'Dew Point Low (°C)',
                    'Humidity High (%)',
                    'Humidity Avg (%)',
                    'Humidity Low (%)',
                    'Wind Speed High (km/h)',
                    'Wind Speed Avg (km/h)',
                    'Wind Speed Low (km/h)',
                    'Pressure Max (mb)',
                    'Pressure Min (mb)',
                    'Precipitation (mm)'
                ]

            row = [
                date,
                temp_high,
                temp_avg,
                temp_low,
                dewpt_high,
                dewpt_avg,
                dewpt_low,
                humidity_high,
                humidity_avg,
                humidity_low,
                wind_speed_high,
                wind_speed_avg,
                wind_speed_low,
                pressure_max,
                pressure_min,
                precip_total,
            ]

        data_rows.append(row)

    return headers, data_rows


def file_prefix():
    """Station part of the CSV file name."""
    return STATION_ID if STATION_ID else DEFAULT_FILE_PREFIX


def output_filename(start_date, end_date):
    """Build the CSV file name: <station>_data_<start_date>_<end_date>.csv"""
    return f"{file_prefix()}_data_{start_date}_{end_date}.csv"


def month_output_filename(start_date):
    """Build the per month CSV file name: <station>_data_<YYYYMM>.csv

    'start_date' is the first day of the month in YYYYMMDD format.
    """
    return f"{file_prefix()}_data_{start_date[:6]}.csv"


def save_to_csv(headers, data, filename):
    """Save the weather data to a CSV file"""
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(headers)
            writer.writerows(data)

        print(f"Data successfully saved to {filename}")
        print(f"Total rows: {len(data)}")
    except IOError as e:
        print(f"Error writing to file: {e}", file=sys.stderr)
        sys.exit(1)


def download_range(start_date, end_date):
    """Download and parse a single date range. Raises WeatherDataError."""
    json_data = fetch_weather_data(STATION_ID, start_date, end_date, API_KEY)
    return parse_weather_data(json_data)


def download_year(year):
    """Download a whole year, one month at a time.

    Returns a list of MonthData, one per successfully downloaded month.
    Months that cannot be downloaded (e.g. months in the future or months
    the station has no data for) are reported as a warning and skipped,
    the remaining months are still returned. Raises WeatherDataError only
    if no month at all could be downloaded.
    """
    year = int(year)
    months = []
    missing = []

    for number in range(1, 13):
        start_date, end_date = month_date_range(number, year)
        label = f"{MONTH_ABBRS[number - 1]} {year}"

        print(f"Fetching {label} ({start_date} to {end_date}) ...")
        try:
            headers, data_rows = download_range(start_date, end_date)
        except WeatherDataError as e:
            print(f"Warning: skipping {label}: {e}", file=sys.stderr)
            missing.append(label)
            continue

        months.append(MonthData(start_date, end_date, headers, data_rows))
        print(f"  {len(data_rows)} days")

    if not months:
        raise WeatherDataError(f"No data could be downloaded for year {year}")

    if missing:
        print(f"Warning: no data for {len(missing)} month(s): "
              f"{', '.join(missing)}", file=sys.stderr)

    return months


def merge_months(months):
    """Merge the data of several months into a single (headers, rows) pair."""
    headers = months[0].headers
    data_rows = [row for month in months for row in month.data_rows]
    return headers, data_rows


def save_months(months):
    """Save each month into its own CSV file."""
    for month in months:
        filename = month_output_filename(month.start_date)
        print(f"Saving data to {filename}...")
        save_to_csv(month.headers, month.data_rows, filename)


def usage():
    prog = sys.argv[0]
    print(f"Usage: {prog} <start_date> <end_date>", file=sys.stderr)
    print(f"       {prog} <month> [year]", file=sys.stderr)
    print(f"       {prog} [--by-month] <year>", file=sys.stderr)
    print("  Dates in YYYYMMDD format, e.g. 20260401 20260430", file=sys.stderr)
    print("  Month as a number 1-12 or an English name, e.g. 4, Apr, April",
          file=sys.stderr)
    print("  Without a year, the most recent occurrence of the month is used",
          file=sys.stderr)
    print("  Year as 4 digits, e.g. 2026 - downloads all its months",
          file=sys.stderr)
    print("  --by-month (-m) saves a whole year as one CSV file per month",
          file=sys.stderr)
    sys.exit(1)


def parse_args(argv):
    """Turn command line arguments into a (mode, value, by_month) triple.

    The mode is either 'range', with (start_date, end_date) as the value,
    or 'year', with the year as the value.
    """
    def is_date(value):
        return len(value) == 8 and value.isdigit()

    def is_year(value):
        return len(value) == 4 and value.isdigit()

    args = [arg for arg in argv[1:] if arg not in ('--by-month', '-m')]
    by_month = len(args) != len(argv) - 1

    if len(args) == 2 and is_date(args[0]) and is_date(args[1]):
        mode, value = 'range', (args[0], args[1])
    elif len(args) == 1 and is_year(args[0]):
        mode, value = 'year', int(args[0])
    elif len(args) in (1, 2):
        year = args[1] if len(args) == 2 else None
        try:
            mode, value = 'range', month_date_range(args[0], year)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            usage()
    else:
        usage()

    if by_month and mode != 'year':
        print("Error: --by-month can only be used when downloading a year",
              file=sys.stderr)
        usage()

    return mode, value, by_month


def main():
    mode, value, by_month = parse_args(sys.argv)

    print(f"Fetching weather data for station {STATION_ID} ...")

    try:
        if mode == 'year':
            year = value
            print(f"Year: {year}")
            months = download_year(year)

            if by_month:
                save_months(months)
                return

            headers, data = merge_months(months)
            start_date, end_date = f"{year:04d}0101", f"{year:04d}1231"
        else:
            start_date, end_date = value
            print(f"Date range: {start_date} to {end_date}")
            headers, data = download_range(start_date, end_date)
    except WeatherDataError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    filename = output_filename(start_date, end_date)
    print(f"Saving data to {filename}...")
    save_to_csv(headers, data, filename)


if __name__ == "__main__":
    main()
