# Weather Data Pipeline

Download and process ERA5 Land reanalysis weather data from the Copernicus Climate Data Store for multiple locations specified in an Excel file.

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

Create an Excel file at `data/coordenadas.xlsx` with these columns:
- `site`: Unique location identifier (e.g., 'ES-HD2', 'GR-ORG39')
- `latitude`: Latitude coordinate
- `longitude`: Longitude coordinate
- `country`: Country code (optional)
- `orchardname`: Location name (optional)

## Quick Start

### Full Pipeline (Download + Aggregate)

```bash
# Download data for all locations and aggregate
python main.py full

# Download specific years and aggregate
python main.py full --start-year 2020 --end-year 2022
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
# Aggregate already downloaded data
python main.py aggregate

# Generate only monthly aggregation
python main.py aggregate --monthly-only
```

## Command Reference

### `main.py download`

Download weather data for all locations in the Excel file.

**Options:**
- `--coordinates PATH`: Path to Excel file (default: `data/coordenadas.xlsx`)
- `--start-year YEAR`: Start year (default: 1950)
- `--end-year YEAR`: End year (default: 2022)
- `--output-dir PATH`: Output directory (default: `era5_data_fresh`)
- `--parallel N`: Number of parallel downloads (default: 2, max: 3)
- `--delay SECONDS`: Delay between requests (default: 3)
- `--skip-existing`: Skip files that already exist
- `--search-valid-coords`: Search for valid coordinates if download fails (default: True)

**Example:**
```bash
python main.py download --start-year 2020 --end-year 2022 --parallel 2 --skip-existing
```

### `main.py aggregate`

Aggregate downloaded data into monthly and yearly summaries.

**Options:**
- `--output-dir PATH`: Input directory with downloaded data (default: `era5_data_fresh`)
- `--monthly-output PATH`: Output file for monthly data (default: `era5_aggregated_monthly.csv`)
- `--yearly-output PATH`: Output file for yearly data (default: `era5_aggregated_yearly.csv`)
- `--monthly-only`: Only generate monthly aggregation
- `--yearly-only`: Only generate yearly aggregation

**Example:**
```bash
python main.py aggregate --monthly-only
```

### `main.py full`

Run the complete pipeline: download data and then aggregate it.

**Options:** Combines all options from `download` and `aggregate` commands.

**Example:**
```bash
python main.py full --start-year 2020 --end-year 2022 --skip-existing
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
era5_aggregated_monthly.csv  - Monthly summaries for all locations
era5_aggregated_yearly.csv   - Yearly summaries for all locations
```

### Aggregated CSV Format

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

## Variables Downloaded

- 2m temperature (t2m)
- Soil temperature level 2 (stl2)
- Evaporation from bare soil
- Potential evaporation
- Total evaporation
- Volumetric soil water layer 2
- Total precipitation (tp)

## Coordinate Validation

When a coordinate fails to return data (e.g., point is in the sea or outside the grid), the system:

1. **Generates candidates**: Creates a grid of test points around the original coordinate (0.1° resolution, ~11 km spacing)
2. **Tests each candidate**: Downloads a tiny sample to verify data availability
3. **Selects closest valid point**: Uses the nearest point with valid data (within 30 km radius)
4. **Records adjustment**: Saves the adjustment distance in `coordinate_adjustment.txt`

This ensures you get data for all locations, even if the original coordinates are slightly off or fall in invalid grid cells.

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
- The script will automatically search for valid coordinates nearby
- Check `coordinate_adjustment.txt` files to see which locations needed adjustment
- If still failing, the location might be too far from valid grid points

### Script Interrupted
- Simply restart with `--skip-existing` flag
- Already downloaded files will be skipped
- Progress will continue from where it stopped

### Out of Memory During Aggregation
- Process locations in smaller batches
- Ensure you have at least 4GB of free RAM

## Project Structure

```
.
├── main.py                      # Main entry point
├── download_weather_data.py     # Download module
├── aggregate_data.py            # Aggregation module
├── data/
│   └── coordenadas.xlsx         # Input coordinates
├── era5_data_fresh/             # Downloaded data
├── era5_aggregated_monthly.csv  # Monthly summaries
└── era5_aggregated_yearly.csv   # Yearly summaries
```

## Features

- **Automatic coordinate validation**: Searches for valid grid points if original coordinates fail
- **Distance tracking**: Records the adjustment distance when alternate coordinates are used
- **Parallel downloads**: Support for concurrent downloads to speed up processing
- **Retry logic**: Automatic retries with exponential backoff for failed requests
- **Progress tracking**: Real-time progress and ETA
- **Resume capability**: Skips already downloaded files
- **Aggregation**: Generates monthly and yearly summaries from downloaded data

