# Weather Data Pipeline

Download and process ERA5 Land reanalysis weather data from the Copernicus Climate Data Store for multiple locations specified in an Excel file, then aggregate it into **daily**, **monthly**, and **yearly** time series (or all of them combined).

## Setup

### 1. Install Dependencies

```bash
uv sync
```

### 2. Configure CDS API Credentials

1. Register at [Copernicus Climate Data Store](https://cds.climate.copernicus.eu)
2. Get your API key from your [profile page](https://cds.climate.copernicus.eu/user)
3. Create a `.cdsapirc` file in your home directory:

```bash
# On Linux/Mac
code ~/.cdsapirc

# Add these lines (replace with your credentials):
url: https://cds.climate.copernicus.eu/api
key: YOUR_UID:YOUR_API_KEY
```

### 3. Prepare Your Coordinates File

Create an Excel file at `data/coordenadas.xlsx`. Two schemas are supported and
auto-detected:

**Orchard schema (canonical):**
- `site`: Unique location identifier (e.g., 'ES-HD2', 'GR-ORG39')
- `latitude`: Latitude coordinate
- `longitude`: Longitude coordinate
- `country`: Country code (optional)
- `orchardname`: Location name (optional)

**Island schema (auto-normalized):**
- `site_id` or `Island`: Location name (used as the `site` identifier)
- `lat`: Latitude coordinate
- `lon`: Longitude coordinate
- `Archipelago`: Used as the `country` (optional)

## Quick Start

### Full Pipeline (Download + Aggregate)

```bash
# Download data for all locations and aggregate (monthly + yearly by default)
python main.py full

# Download specific years and aggregate
python main.py full --start-year 2020 --end-year 2022

# Download and produce ALL time series (daily + monthly + yearly)
python main.py full --daily
```

### Download Only

```bash
# Download data for all locations
python main.py download

# Download with custom settings
python main.py download --start-year 1950 --end-year 2022 --parallel 3 --skip-existing
```

### Aggregate Only

```bash
# Aggregate already downloaded data (monthly + yearly by default)
python main.py aggregate

# Generate only daily aggregation
python main.py aggregate --daily-only

# Generate only monthly aggregation
python main.py aggregate --monthly-only

# Generate only yearly aggregation
python main.py aggregate --yearly-only

# Generate ALL of them combined (daily + monthly + yearly)
python main.py aggregate --daily
```

## Choosing the Time Series Resolution

The aggregation step can produce three resolutions from the same downloaded
data. Each writes its own CSV file:

| Resolution | Flag              | Default output file             |
|------------|-------------------|---------------------------------|
| Daily      | `--daily-only`    | `era5_aggregated_daily.csv`     |
| Monthly    | `--monthly-only`  | `era5_aggregated_monthly.csv`   |
| Yearly     | `--yearly-only`   | `era5_aggregated_yearly.csv`    |

Behavior:

- **No flag** → produces **monthly + yearly** (daily is opt-in because it is the
  largest file).
- **`--daily`** → produces **all three combined** (daily + monthly + yearly).
- **`--daily-only` / `--monthly-only` / `--yearly-only`** → produce **only** that
  single resolution.

These flags work identically on both `main.py aggregate` and `main.py full`.

```bash
# Only daily
python main.py aggregate --daily-only

# Only monthly
python main.py aggregate --monthly-only

# Only yearly
python main.py aggregate --yearly-only

# All combined
python main.py aggregate --daily
```

## Command Reference

### `main.py download`

Download weather data for all locations in the Excel file.

**Options:**
- `--coordinates PATH`: Path to Excel file (default: `data/coordenadas.xlsx`)
- `--start-year YEAR`: Start year (default: 1950)
- `--end-year YEAR`: End year (default: 2022)
- `--output-dir PATH`: Output directory (default: `era5_data_fresh`)
- `--parallel N`: Number of parallel downloads (default: 2, max recommended: 3)
- `--delay SECONDS`: Delay between requests (default: 3)
- `--skip-existing`: Skip files that already exist (and still contain data)
- `--search-valid-coords`: Search for valid coordinates if download fails (default: True)

**Example:**
```bash
python main.py download --start-year 2020 --end-year 2022 --parallel 2 --skip-existing
```

### `main.py aggregate`

Aggregate downloaded data into daily, monthly, and/or yearly summaries.

**Options:**
- `--output-dir PATH`: Input directory with downloaded data (default: `era5_data_fresh`)
- `--daily-output PATH`: Output file for daily data (default: `era5_aggregated_daily.csv`)
- `--monthly-output PATH`: Output file for monthly data (default: `era5_aggregated_monthly.csv`)
- `--yearly-output PATH`: Output file for yearly data (default: `era5_aggregated_yearly.csv`)
- `--daily`: Add daily aggregation alongside the default monthly + yearly (produces all three)
- `--daily-only`: Only generate daily aggregation
- `--monthly-only`: Only generate monthly aggregation
- `--yearly-only`: Only generate yearly aggregation

**Example:**
```bash
python main.py aggregate --daily-only
```

### `main.py full`

Run the complete pipeline: download data and then aggregate it.

**Options:** Combines all options from the `download` and `aggregate` commands
(including `--daily`, `--daily-only`, `--monthly-only`, `--yearly-only`, and the
`--*-output` paths).

**Example:**
```bash
python main.py full --start-year 2020 --end-year 2022 --skip-existing --daily
```

### `check_coordinate_adjustments.py`

Scan a downloaded data directory and report which locations required a
coordinate adjustment (or fell back to full ERA5). Writes a
`coordinate_adjustments_summary.csv` file.

**Options:**
- `--data-dir PATH`: Data directory to check (default: `era5_data_fresh`)

**Example:**
```bash
python check_coordinate_adjustments.py --data-dir era5_data_fresh
```

## Output Structure

### Downloaded Data
```
era5_data_fresh/
  ├── ES-HD2/
  │   ├── ES-HD2_1950_2022.csv
  │   └── coordinate_adjustment.txt (if applicable)
  ├── GR-ORG39/
  │   ├── GR-ORG39_1950_2022.csv
  │   └── coordinate_adjustment.txt
  └── _coordinate_tests/  (temporary test files)
```

### Aggregated Data
```
era5_aggregated_daily.csv    - Daily summaries for all locations (opt-in)
era5_aggregated_monthly.csv  - Monthly summaries for all locations
era5_aggregated_yearly.csv   - Yearly summaries for all locations
```

### Aggregated CSV Format

**Daily aggregation:**
- `location_id`: Site identifier
- `year`: Year
- `month`: Month (1-12)
- `day`: Day of month (1-31)
- `t2m`: Mean 2m temperature (°C)
- `tp`: Total precipitation (mm)
- `stl2`: Mean soil temperature level 2 (°C)

**Monthly aggregation:**
- `location_id`: Site identifier
- `year`: Year
- `month`: Month (1-12)
- `t2m`: Mean 2m temperature (°C)
- `tp`: Total precipitation (mm)
- `stl2`: Mean soil temperature level 2 (°C)

**Yearly aggregation:**
- `location_id`: Site identifier
- `year`: Year
- `t2m`: Mean 2m temperature (°C)
- `tp`: Total precipitation (mm)
- `stl2`: Mean soil temperature level 2 (°C)

Aggregation rules: temperatures (`t2m`, `stl2`) are averaged and converted from
Kelvin to Celsius; precipitation (`tp`) is summed and converted from meters to
millimeters.

## Variables Downloaded

From ERA5-Land (primary dataset `reanalysis-era5-land-timeseries`):

- 2m temperature (t2m)
- Soil temperature level 2 (stl2)
- Evaporation from bare soil
- Potential evaporation
- Total evaporation
- Volumetric soil water layer 2
- Total precipitation (tp)

## Coordinate Validation & Fallbacks

ERA5-Land only has values over land, so some coordinates return an empty
(all-NaN) series or no data at all. The downloader handles this automatically in
three stages:

1. **Empty-data detection**: A download that "succeeds" but contains only NaN
   science values (e.g., a point on an ocean grid cell) is treated as a failure.
   With `--skip-existing`, empty existing files are re-downloaded rather than
   skipped.
2. **Grid search for a valid land cell**: Generates a grid of candidate points
   around the original coordinate (0.1° resolution, ~11 km spacing) up to a
   200 km search radius, tests each with a tiny sample download, and selects the
   nearest point that returns valid data. The adjustment distance is written to
   `coordinate_adjustment.txt`.
3. **Full ERA5 fallback**: For isolated ocean points that ERA5-Land never
   covers, the original coordinate is retried against full ERA5
   (`reanalysis-era5-single-levels-timeseries`), which has ocean coverage. Note
   that this ARCO subset only serves `t2m` and `tp`, so `stl2` may be empty for
   these fallback sites.

Use `check_coordinate_adjustments.py` to review which locations were adjusted or
fell back.

## Tips

### Testing First

Always test with a small subset before running the full pipeline:

```bash
# Test with just 2 years
python main.py full --start-year 2021 --end-year 2022 --skip-existing
```

### Long-Running Downloads

For downloading the full historical period (1950-2022), consider using `screen` or `tmux`:

```bash
screen -S weather_download
python main.py full --skip-existing
# Press Ctrl+A, then D to detach
# Reattach later with: screen -r weather_download
```

### Performance

- **Parallel downloads**: Use `--parallel 2` or `--parallel 3` for faster downloads
- **Skip existing**: Always use `--skip-existing` to avoid re-downloading
- **Delay**: Default 3 seconds between requests is safe; can reduce to 1-2 for faster processing
- **Daily is large**: Only request daily (`--daily` / `--daily-only`) when you
  actually need it; monthly + yearly are the defaults.

### Expected Times

For 51 locations (1950-2022):
- **With 2 parallel downloads**: ~2-3 hours
- **With 3 parallel downloads**: ~1.5-2 hours

## Troubleshooting

### Authentication Failed
- Verify `.cdsapirc` file exists in your home directory
- Check credentials are correct
- Ensure you've accepted terms on the CDS website

### No Data Available
- The script automatically searches for valid coordinates nearby and, as a last
  resort, falls back to full ERA5
- Check `coordinate_adjustment.txt` files (or run `check_coordinate_adjustments.py`)
  to see which locations needed adjustment
- If still failing, the location might be too far from valid grid points

### Script Interrupted
- Simply restart with `--skip-existing` flag
- Already downloaded (non-empty) files will be skipped
- Progress will continue from where it stopped

### Out of Memory During Aggregation
- Process locations in smaller batches
- Ensure you have at least 4GB of free RAM

## Project Structure

```
.
├── main.py                       # Main entry point (download / aggregate / full)
├── download_weather_data.py      # Download module (ERA5-Land + ERA5 fallback)
├── aggregate_data.py             # Aggregation module (daily / monthly / yearly)
├── check_coordinate_adjustments.py  # Report coordinate adjustments
├── data/
│   └── coordenadas.xlsx          # Input coordinates
├── era5_data_fresh/              # Downloaded data
├── era5_aggregated_daily.csv     # Daily summaries (opt-in)
├── era5_aggregated_monthly.csv   # Monthly summaries
└── era5_aggregated_yearly.csv    # Yearly summaries
```

## Features

- **Daily, monthly, and yearly aggregation**: Produce any single resolution or
  all three combined from the same downloaded data
- **Flexible input schemas**: Auto-detects orchard and island coordinate files
- **Automatic coordinate validation**: Searches for valid grid points (up to
  200 km) if original coordinates fail or return empty data
- **Empty-data detection**: Recognizes all-NaN ocean-cell downloads and relocates
  or re-downloads them
- **Full ERA5 fallback**: Retries ocean-only points against full ERA5 coverage
- **Distance tracking**: Records the adjustment distance when alternate
  coordinates are used
- **Parallel downloads**: Support for concurrent downloads to speed up processing
- **Retry logic**: Automatic retries with exponential backoff for failed requests
- **Progress tracking**: Real-time progress and ETA
- **Resume capability**: Skips already downloaded files that contain data
- **Adjustment reporting**: `check_coordinate_adjustments.py` summarizes all
  coordinate changes
