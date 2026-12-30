# Weather Underground Data Scraper

A simple Python application to download weather data from Weather Underground PWS (Personal Weather Station) API and save it to CSV format.

## Features

- Downloads complete daily weather data directly from Weather Underground API
- Simple HTTP requests - no browser automation needed
- Clean numeric data without HTML parsing
- Saves all data to timestamped CSV files
- Includes data for: Temperature, Dew Point, Humidity, Wind Speed, Pressure, and Precipitation

## Requirements

- Python 3.7+
- `requests` library

## Installation

Install the required dependency:

```bash
pip install -r requirements.txt
```

Or simply:

```bash
pip install requests
```

## Configuration

The scraper reads the API key and station ID from a configuration file at
`$HOME/.config/wu-download.conf`. The file uses INI format with a
`[wu-download]` section:

```ini
[wu-download]
API_KEY = your_api_key
STATION_ID = your_station_id
```

If the configuration file does not exist, the scraper falls back to the
`WU_API_KEY` and `WU_STATION_ID` environment variables:

```bash
export WU_API_KEY="your_api_key"
export WU_STATION_ID="your_station_id"
```

## Usage

Run the scraper with the period to download, e.g. a single month:

```bash
python3 weather_scraper.py Apr 2026
```

The script will:
1. Fetch data directly from the Weather Underground API
2. Parse the JSON response
3. Extract the daily weather data for the requested period
4. Save the data to a CSV file named
   `<station_id>_data_<start_date>_<end_date>.csv`, e.g.
   `IABC1_data_20260401_20260430.csv`

Takes only a few seconds to complete!

## Output

The CSV file contains:
- **Header row** with clear column names
- **One data row per day** of the downloaded period
- All measurements as clean numeric values

Example output:
```
Date,Temp High (°F),Temp Avg (°F),Temp Low (°F),Dew Point High (°F),...
2026-04-01,56.3,43.0,33.6,35.4,...
2026-04-02,55.4,42.9,35.4,37.7,...
...
2026-04-30,64.0,44.1,26.2,28.0,...
```

Columns include:
- Date
- Temperature (High, Average, Low)
- Dew Point (High, Average, Low)
- Humidity (High, Average, Low)
- Wind Speed (High, Average, Low)
- Pressure (Max, Min)
- Precipitation (Total)

## Customization

To scrape data from a different station, update the `STATION_ID` value in your
configuration file (see [Configuration](#configuration)).

To scrape a different date range, pass the start and end dates as command-line
arguments in `YYYYMMDD` format:

```bash
python3 weather_scraper.py 20260401 20260430
```

To download a whole month, pass just the month, either as a number `1`-`12` or
as an English name (`Apr`, `April`, case insensitive):

```bash
python3 weather_scraper.py 4
python3 weather_scraper.py Apr
```

Without a year, the most recent occurrence of the month is used: the current
year, or the previous year if that month has not started yet. A year can also
be given explicitly:

```bash
python3 weather_scraper.py Apr 2025
```

To download a whole year, pass the year as four digits:

```bash
python3 weather_scraper.py 2026
```

The year is downloaded month by month into a single CSV file. Months that
cannot be downloaded (months in the future, or months the station has no data
for) are reported as a warning and skipped - the remaining months are still
saved. The download only fails if no month at all could be downloaded.

To save each month of the year into a separate CSV file, named
`<station_id>_data_<YYYYMM>.csv` (e.g. `IABC1_data_202604.csv`), add
`--by-month` (or `-m`):

```bash
python3 weather_scraper.py --by-month 2026
```

## Plotting

`plot_weather.py` reads a CSV file produced by the scraper and generates a chart
of temperature, dew point, humidity, wind speed, pressure, and precipitation.

```bash
python3 plot_weather.py <csv_file> [output.png]
```

If no output file is given, the plot is saved next to the CSV file with a `.png`
extension. Requires the `matplotlib` library.

## How It Works

Instead of scraping HTML, this app uses the official Weather Underground API endpoint that the website itself uses. This is much faster, simpler, and more reliable than browser automation.
