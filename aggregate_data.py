"""
Aggregate ERA5 Weather Data

This module aggregates ERA5 climate data into monthly and yearly summaries.
It processes CSV files downloaded from the ERA5 API and creates aggregated datasets.
"""

import pandas as pd
import argparse
from pathlib import Path
from tqdm import tqdm


def aggregate_location_monthly(location_path, location_id):
    """
    Aggregate data for a single location by month.
    
    Args:
        location_path: Path to the location directory
        location_id: Location identifier (e.g., 'ES-HD2')
    
    Returns:
        DataFrame with monthly aggregated data or None if data is incomplete
    """
    csv_files = list(Path(location_path).glob("*.csv"))
    
    # Filter out coordinate adjustment files
    csv_files = [f for f in csv_files if 'coordinate' not in f.name.lower()]
    
    if len(csv_files) == 0:
        print(f"  Warning: No CSV files in {location_path}")
        return None
    
    # Try to read the main data file (the one with all variables)
    data_file = None
    for csv_file in csv_files:
        # Look for the main download file (not processed CSVs)
        if csv_file.stat().st_size > 1000:  # At least 1KB
            data_file = csv_file
            break
    
    if data_file is None:
        print(f"  Warning: No valid data file found for {location_id}")
        return None
    
    try:
        # Read the CSV file
        df = pd.read_csv(data_file)
        
        # Check if it has a time column
        time_col = None
        for col in ['valid_time', 'time', 'date']:
            if col in df.columns:
                time_col = col
                break
        
        if time_col is None:
            print(f"  Warning: No time column found in {data_file}")
            return None
        
        # Parse time
        df[time_col] = pd.to_datetime(df[time_col])
        df['year'] = df[time_col].dt.year
        df['month'] = df[time_col].dt.month
        
        # Aggregate by year and month
        agg_dict = {}
        
        # Temperature (t2m) - mean
        if 't2m' in df.columns:
            agg_dict['t2m'] = 'mean'
        
        # Soil temperature (stl2) - mean  
        if 'stl2' in df.columns:
            agg_dict['stl2'] = 'mean'
        
        # Precipitation (tp) - sum
        if 'tp' in df.columns:
            agg_dict['tp'] = 'sum'
        
        if not agg_dict:
            print(f"  Warning: No recognized variables in {data_file}")
            return None
        
        # Group and aggregate
        result = df.groupby(['year', 'month']).agg(agg_dict).reset_index()
        
        # Convert from Kelvin to Celsius
        if 't2m' in result.columns:
            result['t2m'] = result['t2m'] - 273.15
        if 'stl2' in result.columns:
            result['stl2'] = result['stl2'] - 273.15
        
        # Convert precipitation from meters to millimeters
        if 'tp' in result.columns:
            result['tp'] = result['tp'] * 1000
        
        # Add location_id
        result.insert(0, 'location_id', location_id)
        
        return result
        
    except Exception as e:
        print(f"  Error processing {location_id}: {e}")
        return None


def aggregate_location_daily(location_path, location_id):
    """
    Aggregate data for a single location by day.

    Args:
        location_path: Path to the location directory
        location_id: Location identifier (e.g., 'ES-HD2')

    Returns:
        DataFrame with daily aggregated data or None if data is incomplete
    """
    csv_files = list(Path(location_path).glob("*.csv"))
    csv_files = [f for f in csv_files if 'coordinate' not in f.name.lower()]

    if len(csv_files) == 0:
        print(f"  Warning: No CSV files in {location_path}")
        return None

    data_file = None
    for csv_file in csv_files:
        if csv_file.stat().st_size > 1000:
            data_file = csv_file
            break

    if data_file is None:
        print(f"  Warning: No valid data file found for {location_id}")
        return None

    try:
        df = pd.read_csv(data_file)

        time_col = None
        for col in ['valid_time', 'time', 'date']:
            if col in df.columns:
                time_col = col
                break

        if time_col is None:
            print(f"  Warning: No time column found in {data_file}")
            return None

        df[time_col] = pd.to_datetime(df[time_col])
        df['year'] = df[time_col].dt.year
        df['month'] = df[time_col].dt.month
        df['day'] = df[time_col].dt.day

        agg_dict = {}
        if 't2m' in df.columns:
            agg_dict['t2m'] = 'mean'
        if 'stl2' in df.columns:
            agg_dict['stl2'] = 'mean'
        if 'tp' in df.columns:
            agg_dict['tp'] = 'sum'

        if not agg_dict:
            print(f"  Warning: No recognized variables in {data_file}")
            return None

        result = df.groupby(['year', 'month', 'day']).agg(agg_dict).reset_index()

        # Convert from Kelvin to Celsius
        if 't2m' in result.columns:
            result['t2m'] = result['t2m'] - 273.15
        if 'stl2' in result.columns:
            result['stl2'] = result['stl2'] - 273.15

        # Convert precipitation from meters to millimeters
        if 'tp' in result.columns:
            result['tp'] = result['tp'] * 1000

        result.insert(0, 'location_id', location_id)

        return result

    except Exception as e:
        print(f"  Error processing {location_id}: {e}")
        return None


def aggregate_location_yearly(location_path, location_id):
    """
    Aggregate data for a single location by year.
    
    Args:
        location_path: Path to the location directory
        location_id: Location identifier (e.g., 'ES-HD2')
    
    Returns:
        DataFrame with yearly aggregated data or None if data is incomplete
    """
    csv_files = list(Path(location_path).glob("*.csv"))
    csv_files = [f for f in csv_files if 'coordinate' not in f.name.lower()]
    
    if len(csv_files) == 0:
        return None
    
    data_file = None
    for csv_file in csv_files:
        if csv_file.stat().st_size > 1000:
            data_file = csv_file
            break
    
    if data_file is None:
        return None
    
    try:
        df = pd.read_csv(data_file)
        
        time_col = None
        for col in ['valid_time', 'time', 'date']:
            if col in df.columns:
                time_col = col
                break
        
        if time_col is None:
            return None
        
        df[time_col] = pd.to_datetime(df[time_col])
        df['year'] = df[time_col].dt.year
        
        agg_dict = {}
        if 't2m' in df.columns:
            agg_dict['t2m'] = 'mean'
        if 'stl2' in df.columns:
            agg_dict['stl2'] = 'mean'
        if 'tp' in df.columns:
            agg_dict['tp'] = 'sum'
        
        if not agg_dict:
            return None
        
        result = df.groupby('year').agg(agg_dict).reset_index()
        
        # Convert units
        if 't2m' in result.columns:
            result['t2m'] = result['t2m'] - 273.15
        if 'stl2' in result.columns:
            result['stl2'] = result['stl2'] - 273.15
        if 'tp' in result.columns:
            result['tp'] = result['tp'] * 1000
        
        result.insert(0, 'location_id', location_id)
        
        return result
        
    except Exception as e:
        print(f"  Error processing {location_id}: {e}")
        return None


def aggregate_daily(input_dir, output_file):
    """
    Aggregate all locations into daily summaries.

    Args:
        input_dir: Directory containing location subdirectories
        output_file: Output CSV file path
    """
    input_path = Path(input_dir)

    if not input_path.exists():
        print(f"❌ Error: {input_dir} does not exist!")
        return

    location_dirs = [d for d in input_path.iterdir() if d.is_dir() and not d.name.startswith('_')]

    print(f"Found {len(location_dirs)} locations to process")
    print(f"Aggregating daily data...")

    all_data = []
    success_count = 0
    fail_count = 0

    for location_dir in tqdm(location_dirs, desc="Processing locations"):
        location_id = location_dir.name

        try:
            location_data = aggregate_location_daily(location_dir, location_id)

            if location_data is not None:
                all_data.append(location_data)
                success_count += 1
            else:
                fail_count += 1
        except Exception as e:
            print(f"  Error processing {location_id}: {e}")
            fail_count += 1
            continue

    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        final_df = final_df.sort_values(['location_id', 'year', 'month', 'day']).reset_index(drop=True)
        final_df.to_csv(output_file, index=False)

        print(f"\n✅ Daily aggregation complete!")
        print(f"   Output: {output_file}")
        print(f"   Total rows: {len(final_df)}")
        print(f"   Locations: {final_df['location_id'].nunique()}")
        print(f"   Year range: {final_df['year'].min()} - {final_df['year'].max()}")
        print(f"   Success: {success_count}, Failed: {fail_count}")
    else:
        print("❌ No data was processed successfully")


def aggregate_monthly(input_dir, output_file):
    """
    Aggregate all locations into monthly summaries.
    
    Args:
        input_dir: Directory containing location subdirectories
        output_file: Output CSV file path
    """
    input_path = Path(input_dir)
    
    if not input_path.exists():
        print(f"❌ Error: {input_dir} does not exist!")
        return
    
    location_dirs = [d for d in input_path.iterdir() if d.is_dir() and not d.name.startswith('_')]
    
    print(f"Found {len(location_dirs)} locations to process")
    print(f"Aggregating monthly data...")
    
    all_data = []
    success_count = 0
    fail_count = 0
    
    for location_dir in tqdm(location_dirs, desc="Processing locations"):
        location_id = location_dir.name
        
        try:
            location_data = aggregate_location_monthly(location_dir, location_id)
            
            if location_data is not None:
                all_data.append(location_data)
                success_count += 1
            else:
                fail_count += 1
        except Exception as e:
            print(f"  Error processing {location_id}: {e}")
            fail_count += 1
            continue
    
    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        final_df = final_df.sort_values(['location_id', 'year', 'month']).reset_index(drop=True)
        final_df.to_csv(output_file, index=False)
        
        print(f"\n✅ Monthly aggregation complete!")
        print(f"   Output: {output_file}")
        print(f"   Total rows: {len(final_df)}")
        print(f"   Locations: {final_df['location_id'].nunique()}")
        print(f"   Year range: {final_df['year'].min()} - {final_df['year'].max()}")
        print(f"   Success: {success_count}, Failed: {fail_count}")
    else:
        print("❌ No data was processed successfully")


def aggregate_yearly(input_dir, output_file):
    """
    Aggregate all locations into yearly summaries.
    
    Args:
        input_dir: Directory containing location subdirectories
        output_file: Output CSV file path
    """
    input_path = Path(input_dir)
    
    if not input_path.exists():
        print(f"❌ Error: {input_dir} does not exist!")
        return
    
    location_dirs = [d for d in input_path.iterdir() if d.is_dir() and not d.name.startswith('_')]
    
    print(f"Found {len(location_dirs)} locations to process")
    print(f"Aggregating yearly data...")
    
    all_data = []
    success_count = 0
    fail_count = 0
    
    for location_dir in tqdm(location_dirs, desc="Processing locations"):
        location_id = location_dir.name
        
        try:
            location_data = aggregate_location_yearly(location_dir, location_id)
            
            if location_data is not None:
                all_data.append(location_data)
                success_count += 1
            else:
                fail_count += 1
        except Exception as e:
            print(f"  Error processing {location_id}: {e}")
            fail_count += 1
            continue
    
    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        final_df = final_df.sort_values(['location_id', 'year']).reset_index(drop=True)
        final_df.to_csv(output_file, index=False)
        
        print(f"\n✅ Yearly aggregation complete!")
        print(f"   Output: {output_file}")
        print(f"   Total rows: {len(final_df)}")
        print(f"   Locations: {final_df['location_id'].nunique()}")
        print(f"   Year range: {final_df['year'].min()} - {final_df['year'].max()}")
        print(f"   Success: {success_count}, Failed: {fail_count}")
    else:
        print("❌ No data was processed successfully")


def main():
    parser = argparse.ArgumentParser(
        description="Aggregate ERA5 weather data into monthly and yearly summaries"
    )
    parser.add_argument(
        "--input-dir",
        type=str,
        default="era5_data_fresh",
        help="Input directory with location subdirectories (default: era5_data_fresh)"
    )
    parser.add_argument(
        "--daily",
        action="store_true",
        help="Generate daily aggregation"
    )
    parser.add_argument(
        "--monthly",
        action="store_true",
        help="Generate monthly aggregation"
    )
    parser.add_argument(
        "--yearly",
        action="store_true",
        help="Generate yearly aggregation"
    )
    parser.add_argument(
        "--daily-output",
        type=str,
        default="era5_aggregated_daily.csv",
        help="Output file for daily aggregation (default: era5_aggregated_daily.csv)"
    )
    parser.add_argument(
        "--monthly-output",
        type=str,
        default="era5_aggregated_monthly.csv",
        help="Output file for monthly aggregation (default: era5_aggregated_monthly.csv)"
    )
    parser.add_argument(
        "--yearly-output",
        type=str,
        default="era5_aggregated_yearly.csv",
        help="Output file for yearly aggregation (default: era5_aggregated_yearly.csv)"
    )
    
    args = parser.parse_args()
    
    # If none specified, do monthly + yearly (daily is opt-in, it's large)
    if not args.daily and not args.monthly and not args.yearly:
        args.monthly = True
        args.yearly = True

    print(f"\n{'='*70}")
    print(f"ERA5 Data Aggregation")
    print(f"{'='*70}")
    print(f"Input directory: {args.input_dir}")

    if args.daily:
        print(f"\nGenerating daily aggregation...")
        aggregate_daily(args.input_dir, args.daily_output)

    if args.monthly:
        print(f"\nGenerating monthly aggregation...")
        aggregate_monthly(args.input_dir, args.monthly_output)
    
    if args.yearly:
        print(f"\nGenerating yearly aggregation...")
        aggregate_yearly(args.input_dir, args.yearly_output)
    
    print(f"\n{'='*70}")
    print("Aggregation complete!")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
