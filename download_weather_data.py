"""
ERA5 Land Weather Data Downloader

This module handles downloading ERA5 Land data for specified coordinates.
It includes:
- Coordinate validation and search for valid grid points when needed
- Parallel downloading support
- Retry logic with exponential backoff
- Progress tracking
"""

import cdsapi
import time
import argparse
import zipfile
import functools
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# Configuration
DELAY_BETWEEN_REQUESTS = 3
MAX_RETRIES = 3
INITIAL_RETRY_DELAY = 10
DATASET = "reanalysis-era5-land-timeseries"

# Fallback dataset for points ERA5-Land does not cover (e.g. tiny ocean
# islands below the land-sea mask). Full ERA5 has ocean coverage too.
FALLBACK_DATASET = "reanalysis-era5-single-levels-timeseries"

# Variables to download
VARIABLES = [
    "2m_temperature",
    "soil_temperature_level_2",
    "evaporation_from_bare_soil",
    "potential_evaporation",
    "total_evaporation",
    "volumetric_soil_water_layer_2",
    "total_precipitation",
]

# Minimal variable set for the ERA5 fallback (used for ocean islands with no
# ERA5-Land coverage). NOTE: the ERA5 single-levels *timeseries* ARCO subset
# only serves t2m and tp; soil_temperature_level_2 is silently dropped, so
# fallback sites end up with empty stl2. That is acceptable here.
FALLBACK_VARIABLES = [
    "2m_temperature",
    "soil_temperature_level_2",
    "total_precipitation",
]

# Thread-safe counters
progress_lock = threading.Lock()
completed_count = 0
failed_sites = []


def load_coordinates(excel_path):
    """
    Load coordinates from Excel file and return unique sites.
    
    Args:
        excel_path: Path to Excel file with columns: site, latitude, longitude, country, orchardname
    
    Returns:
        DataFrame with unique sites
    """
    print(f"Reading coordinates from: {excel_path}")
    df = pd.read_excel(excel_path)
    df = normalize_coordinates(df)
    
    # Keep only the first occurrence of each site
    unique_sites = df.drop_duplicates(subset="site", keep="first")
    
    print(f"Total rows in file: {len(df)}")
    print(f"Unique sites found: {len(unique_sites)}")
    
    return unique_sites[["site", "latitude", "longitude", "country", "orchardname"]]


def normalize_coordinates(df):
    """
    Normalize different Excel schemas into the canonical columns expected
    downstream: site, latitude, longitude, country, orchardname.

    Supports:
      - The original orchard file (site, latitude, longitude, country, orchardname)
      - The simple island file (site_id, Island, Archipelago, lat, lon, ...)
    """
    # Already in canonical form
    if {"site", "latitude", "longitude"}.issubset(df.columns):
        for col in ("country", "orchardname"):
            if col not in df.columns:
                df[col] = ""
        return df

    # Simple island schema: one name + lat/lon per row
    if {"lat", "lon"}.issubset(df.columns):
        name_col = "Island" if "Island" in df.columns else "site_id"
        return pd.DataFrame({
            "site": df[name_col].astype(str),
            "latitude": df["lat"],
            "longitude": df["lon"],
            "country": df["Archipelago"] if "Archipelago" in df.columns else "",
            "orchardname": df[name_col].astype(str),
        })

    raise ValueError(
        f"Unrecognized coordinate file schema. Columns found: {list(df.columns)}"
    )


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance in km between two coordinates."""
    R = 6371  # Earth's radius in kilometers
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
    c = 2 * np.arcsin(np.sqrt(a))
    return R * c


def generate_candidate_coordinates(original_lat, original_lon, max_distance_km=200):
    """
    Generate candidate coordinates to test, ordered by distance from original.
    Uses 0.1° grid resolution (~11 km).
    
    Args:
        original_lat: Original latitude
        original_lon: Original longitude
        max_distance_km: Maximum distance to search in km (default 200)
    
    Returns:
        List of (lat, lon, distance_km) tuples, sorted by distance
    """
    max_degrees = max_distance_km / 111  # rough conversion
    candidates = []
    
    # Generate grid points at 0.1° resolution
    for dlat in np.arange(-max_degrees, max_degrees + 0.05, 0.1):
        for dlon in np.arange(-max_degrees, max_degrees + 0.05, 0.1):
            test_lat = round(original_lat + dlat, 1)
            test_lon = round(original_lon + dlon, 1)
            distance = haversine_distance(original_lat, original_lon, test_lat, test_lon)
            
            if distance <= max_distance_km:
                candidates.append((test_lat, test_lon, distance))
    
    # Sort by distance
    candidates.sort(key=lambda x: x[2])
    return candidates


def test_coordinate(client, lat, lon, location_id):
    """
    Test if a coordinate has valid data by downloading a tiny sample.
    
    Args:
        client: CDS API client
        lat: Latitude to test
        lon: Longitude to test
        location_id: Location identifier
    
    Returns:
        (has_data, temperature_celsius) or (False, None) if no data
    """
    output_file = Path(f"test_{location_id}_{lat}_{lon}.csv")
    try:
        request = {
            "variable": ["2m_temperature"],
            "location": {"latitude": lat, "longitude": lon},
            "date": ["2020-06-15/2020-06-15"],
            "data_format": "csv",
        }

        client.retrieve(DATASET, request).download(str(output_file))

        # The timeseries API may return a ZIP even for a single variable;
        # normalize it to a plain CSV before reading.
        merge_timeseries_zip(output_file)

        # Check if data exists
        df = pd.read_csv(output_file)

        if len(df) > 0 and 't2m' in df.columns:
            valid = df['t2m'].dropna()
            if len(valid) > 0:
                temp_celsius = valid.iloc[0] - 273.15
                return True, temp_celsius

        return False, None

    except Exception:
        return False, None
    finally:
        if output_file.exists():
            output_file.unlink()


def find_valid_coordinate(site_info, test_dir, search_radius_km=200):
    """
    Find a valid coordinate for a location by testing candidates.
    
    Args:
        site_info: Dictionary with site, latitude, longitude
        test_dir: Directory for test files
        search_radius_km: Maximum search radius in km
    
    Returns:
        Dict with valid coordinates or None if not found
    """
    site_name = site_info["site"]
    orig_lat = site_info["latitude"]
    orig_lon = site_info["longitude"]
    
    print(f"\n[{site_name}] Original coordinate seems invalid. Searching for valid alternative...")
    print(f"[{site_name}] Original: ({orig_lat:.4f}, {orig_lon:.4f})")
    
    # Generate candidates
    candidates = generate_candidate_coordinates(orig_lat, orig_lon, search_radius_km)
    print(f"[{site_name}] Testing {len(candidates)} candidate coordinates...")
    
    client = cdsapi.Client()
    
    for i, (test_lat, test_lon, distance) in enumerate(candidates):
        if i % 10 == 0:  # Progress every 10 attempts
            print(f"[{site_name}] Tested {i}/{len(candidates)} candidates...")
        
        has_data, temp = test_coordinate(client, test_lat, test_lon, site_name)
        
        if has_data:
            print(f"[{site_name}] ✓ Found valid coordinates: ({test_lat}, {test_lon})")
            print(f"[{site_name}] Distance from original: {distance:.1f} km")
            print(f"[{site_name}] Test temperature: {temp:.1f}°C")
            
            return {
                "site": site_name,
                "original_lat": orig_lat,
                "original_lon": orig_lon,
                "latitude": test_lat,
                "longitude": test_lon,
                "coordinate_adjustment_km": round(distance, 2),
                "country": site_info.get("country", ""),
                "orchardname": site_info.get("orchardname", "")
            }
        
        time.sleep(2)  # Small delay between tests
    
    print(f"[{site_name}] ✗ No valid coordinate found within {search_radius_km} km")
    return None


def merge_timeseries_zip(output_file):
    """
    The CDS timeseries API returns a ZIP (named *.csv) containing one CSV per
    variable group, each with columns [valid_time, <var>, latitude, longitude].

    This merges them into a single real CSV on valid_time so the aggregation
    step (which expects one file with t2m/stl2/tp/... columns) can read it.
    """
    output_file = Path(output_file)

    # Already a plain CSV (or empty) -> nothing to do
    if not zipfile.is_zipfile(output_file):
        return

    merged = None
    with zipfile.ZipFile(output_file) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(".csv"):
                continue
            with zf.open(name) as fh:
                df = pd.read_csv(fh)
            if "valid_time" not in df.columns:
                continue
            if merged is None:
                merged = df
            else:
                # Bring in only the new variable columns to avoid dup lat/lon
                value_cols = [
                    c for c in df.columns
                    if c not in ("valid_time", "latitude", "longitude")
                ]
                merged = merged.merge(
                    df[["valid_time"] + value_cols], on="valid_time", how="outer"
                )

    if merged is None:
        return

    merged = merged.sort_values("valid_time")
    merged.to_csv(output_file, index=False)


def is_empty_data(output_file):
    """
    Check whether a downloaded timeseries file contains no usable data.

    ERA5-Land only has values over land. For points that fall on an ocean grid
    cell the API still returns a valid CSV, but every science value is NaN.
    Such a download "succeeds" yet is useless, so we treat it as empty and let
    the grid search relocate the point to the nearest valid land cell.

    Returns:
        True if the file is missing, unreadable, or all science values are NaN.
    """
    output_file = Path(output_file)
    if not output_file.exists():
        return True

    try:
        df = pd.read_csv(output_file)
    except Exception:
        return True

    if len(df) == 0:
        return True

    science_cols = [
        c for c in df.columns
        if c not in ("valid_time", "time", "date", "latitude", "longitude")
    ]
    if not science_cols:
        return True

    # Empty if not a single science value is present across the whole series
    return df[science_cols].notna().to_numpy().sum() == 0


def download_with_retry(client, dataset, request, output_file, max_retries=MAX_RETRIES):
    """
    Download data with exponential backoff retry logic.
    
    Returns:
        True if successful, False otherwise
    """
    for attempt in range(max_retries):
        try:
            client.retrieve(dataset, request).download(str(output_file))
            merge_timeseries_zip(output_file)
            return True
        except Exception as e:
            error_msg = str(e)
            
            # Check if it's a data availability error (don't retry)
            if "NoDataError" in error_msg or "No data is available" in error_msg:
                return False
            
            if attempt < max_retries - 1:
                retry_delay = INITIAL_RETRY_DELAY * (2**attempt)
                time.sleep(retry_delay)
            else:
                return False
    
    return False


def download_site_data(site_info, start_year, end_year, output_dir, delay=3, 
                      skip_existing=True, search_valid_coords=True):
    """
    Download data for a specific site using timeseries API.
    If download fails due to invalid coordinates, searches for valid alternatives.
    
    Args:
        site_info: Dict with site, latitude, longitude, country, orchardname
        start_year: Start year
        end_year: End year
        output_dir: Output directory
        delay: Delay between requests in seconds
        skip_existing: Skip if file already exists
        search_valid_coords: Search for valid coordinates if original fails
    
    Returns:
        True if successful, False otherwise
    """
    global completed_count, failed_sites
    
    site_name = site_info["site"]
    lat = site_info["latitude"]
    lon = site_info["longitude"]
    
    # Create site-specific output directory
    site_dir = output_dir / site_name
    site_dir.mkdir(exist_ok=True, parents=True)
    
    print(f"[{site_name}] Starting download")
    print(f"[{site_name}] Coordinates: ({lat:.6f}, {lon:.6f})")
    
    # Output file for entire date range
    output_file = site_dir / f"{site_name}_{start_year}_{end_year}.csv"
    
    # Check for coordinate adjustment metadata
    adjustment_file = site_dir / "coordinate_adjustment.txt"
    
    # Skip if file already exists AND actually contains data
    if output_file.exists() and skip_existing:
        if not is_empty_data(output_file):
            print(f"[{site_name}] File already exists. Skipping...")
            with progress_lock:
                completed_count += 1
            return True
        print(f"[{site_name}] Existing file is empty (all NaN). Re-downloading...")
    
    # Initialize CDS API client
    client = cdsapi.Client()
    
    # Request using timeseries API format
    request = {
        "variable": VARIABLES,
        "location": {"longitude": lon, "latitude": lat},
        "date": [f"{start_year}-01-01/{end_year}-12-31"],
        "data_format": "csv",
    }
    
    print(f"[{site_name}] Downloading full timeseries ({start_year}-{end_year})...")
    
    success = download_with_retry(client, DATASET, request, output_file)

    # A download can "succeed" but return an all-NaN file (e.g. ocean grid
    # cell for ERA5-Land). Treat that as a failure so the grid search runs.
    if success and is_empty_data(output_file):
        print(f"[{site_name}] Download returned no usable data (all NaN).")
        success = False

    # If failed/empty and search is enabled, try to find valid coordinates
    if not success and search_valid_coords:
        print(f"[{site_name}] Searching for valid coordinates...")
        
        test_dir = output_dir / "_coordinate_tests"
        test_dir.mkdir(exist_ok=True)
        
        valid_coord_info = find_valid_coordinate(site_info, test_dir)
        
        if valid_coord_info:
            # Try again with valid coordinates
            lat = valid_coord_info["latitude"]
            lon = valid_coord_info["longitude"]
            adjustment_km = valid_coord_info["coordinate_adjustment_km"]
            
            request["location"] = {"longitude": lon, "latitude": lat}
            
            print(f"[{site_name}] Retrying with adjusted coordinates...")
            success = download_with_retry(client, DATASET, request, output_file)

            # Guard against the relocated point also being empty
            if success and is_empty_data(output_file):
                print(f"[{site_name}] Adjusted coordinates still returned no data.")
                success = False
            
            if success:
                # Save adjustment info
                with open(adjustment_file, 'w') as f:
                    f.write(f"Original: ({site_info['latitude']:.6f}, {site_info['longitude']:.6f})\n")
                    f.write(f"Adjusted: ({lat:.6f}, {lon:.6f})\n")
                    f.write(f"Distance: {adjustment_km} km\n")
                print(f"[{site_name}] ✓ Success with adjusted coordinates!")

    # Final fallback: ERA5-Land has no data for some isolated ocean islands.
    # Retry the ORIGINAL coordinates against full ERA5, which covers oceans.
    if not success:
        orig_lat = site_info["latitude"]
        orig_lon = site_info["longitude"]
        print(f"[{site_name}] No ERA5-Land data. Falling back to full ERA5...")

        fallback_request = {
            "variable": FALLBACK_VARIABLES,
            "location": {"longitude": orig_lon, "latitude": orig_lat},
            "date": [f"{start_year}-01-01/{end_year}-12-31"],
            "data_format": "csv",
        }
        success = download_with_retry(
            client, FALLBACK_DATASET, fallback_request, output_file
        )

        if success and is_empty_data(output_file):
            print(f"[{site_name}] Full ERA5 also returned no data.")
            success = False

        if success:
            with open(adjustment_file, 'w') as f:
                f.write(f"Original: ({orig_lat:.6f}, {orig_lon:.6f})\n")
                f.write(f"Source: {FALLBACK_DATASET} (ERA5-Land had no coverage)\n")
            print(f"[{site_name}] ✓ Success with full ERA5 fallback!")

    with progress_lock:
        completed_count += 1
        if success:
            print(f"[{site_name}] ✓ Success! ({completed_count} sites completed)")
        else:
            print(f"[{site_name}] ✗ Failed")
            failed_sites.append(site_name)
    
    # Add delay between requests
    if delay > 0:
        time.sleep(delay)
    
    return success


def main():
    global completed_count, failed_sites
    
    parser = argparse.ArgumentParser(
        description="Download ERA5 Land data for specific coordinates"
    )
    parser.add_argument(
        "--coordinates",
        type=str,
        default="data/coordenadas.xlsx",
        help="Path to Excel file with coordinates (default: data/coordenadas.xlsx)",
    )
    parser.add_argument(
        "--start-year", type=int, default=1950, help="Start year (default: 1950)"
    )
    parser.add_argument(
        "--end-year", type=int, default=2022, help="End year (default: 2022)"
    )
    parser.add_argument(
        "--delay",
        type=int,
        default=3,
        help="Delay between requests in seconds (default: 3)",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=2,
        help="Number of parallel downloads (default: 2, max recommended: 3)",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip files that already exist",
    )
    parser.add_argument(
        "--search-valid-coords",
        action="store_true",
        default=True,
        help="Search for valid coordinates if original fails (default: True)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="era5_data_fresh",
        help="Output directory for downloaded files (default: era5_data_fresh)",
    )
    
    args = parser.parse_args()
    
    # Load unique coordinates
    try:
        sites_df = load_coordinates(args.coordinates)
    except Exception as e:
        print(f"Error loading coordinates: {e}")
        return
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Calculate total requests
    num_sites = len(sites_df)
    years_span = args.end_year - args.start_year + 1
    
    print(f"\n{'='*70}")
    print(f"ERA5 Land Weather Data Download")
    print(f"{'='*70}")
    print(f"Number of unique sites: {num_sites}")
    print(f"Period: {args.start_year} - {args.end_year} ({years_span} years)")
    print(f"Output format: CSV")
    print(f"Parallel downloads: {args.parallel}")
    print(f"Delay between requests: {args.delay} seconds")
    print(f"Skip existing files: {args.skip_existing}")
    print(f"Search for valid coordinates: {args.search_valid_coords}")
    print(f"Estimated minimum time: {(num_sites * args.delay) / (3600 * args.parallel):.1f} hours")
    print(f"Output directory: {output_dir.absolute()}")
    print(f"{'='*70}\n")
    
    # Confirm before starting
    if not args.skip_existing:
        print("⚠️  WARNING: This will redownload ALL data, even if files exist!")
        response = input("Continue? (yes/no): ")
        if response.lower() != 'yes':
            print("Download cancelled")
            return
    
    start_time = datetime.now()
    completed_count = 0
    failed_sites = []
    
    # Convert dataframe to list of dicts for easier threading
    sites_list = [row.to_dict() for _, row in sites_df.iterrows()]
    
    print(f"\nStarting parallel download with {args.parallel} workers...\n")
    
    # Download with parallelization
    with ThreadPoolExecutor(max_workers=args.parallel) as executor:
        futures = {
            executor.submit(
                download_site_data,
                site_info,
                args.start_year,
                args.end_year,
                output_dir,
                args.delay,
                args.skip_existing,
                args.search_valid_coords
            ): site_info['site']
            for site_info in sites_list
        }
        
        # Wait for all to complete
        for future in as_completed(futures):
            site_name = futures[future]
            try:
                future.result()
            except Exception as e:
                print(f"\n✗ Exception for {site_name}: {e}")
                with progress_lock:
                    failed_sites.append(site_name)
    
    total_time = (datetime.now() - start_time).total_seconds()
    
    # Final summary
    print(f"\n{'='*70}")
    print("DOWNLOAD COMPLETED!")
    print(f"{'='*70}")
    print(f"Total sites: {num_sites}")
    print(f"Successfully downloaded: {num_sites - len(failed_sites)}")
    print(f"Failed: {len(failed_sites)}")
    print(f"Total time: {total_time/3600:.2f} hours")
    print(f"Average time per site: {total_time/num_sites:.1f} seconds")
    print(f"Data saved in: {output_dir.absolute()}")
    
    if failed_sites:
        print(f"\n⚠️  Failed sites:")
        for site in failed_sites:
            print(f"  - {site}")
    
    print(f"{'='*70}")


if __name__ == "__main__":
    main()
