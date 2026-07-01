"""
Weather Data Pipeline - Main Entry Point

This script provides a simple interface to:
1. Download ERA5 weather data for coordinates specified in an Excel file
2. Aggregate the downloaded data into monthly and yearly summaries

Usage:
    # Download data for all locations
    python main.py download
    
    # Download data only for specific years
    python main.py download --start-year 2020 --end-year 2022
    
    # Aggregate downloaded data
    python main.py aggregate
    
    # Run full pipeline (download + aggregate)
    python main.py full
"""

import sys
import argparse
from pathlib import Path


def download_data(args):
    """Run the download pipeline."""
    import download_weather_data
    
    # Build arguments for download script
    download_args = [
        "--coordinates", args.coordinates,
        "--start-year", str(args.start_year),
        "--end-year", str(args.end_year),
        "--output-dir", args.output_dir,
        "--parallel", str(args.parallel),
        "--delay", str(args.delay),
    ]
    
    if args.skip_existing:
        download_args.append("--skip-existing")
    
    if args.search_valid_coords:
        download_args.append("--search-valid-coords")
    
    # Override sys.argv and run
    sys.argv = ["download_weather_data.py"] + download_args
    download_weather_data.main()


def aggregate_data(args):
    """Run the aggregation pipeline."""
    import aggregate_data as agg
    
    # Build arguments for aggregate script
    agg_args = [
        "--input-dir", args.output_dir,
        "--daily-output", args.daily_output,
        "--monthly-output", args.monthly_output,
        "--yearly-output", args.yearly_output,
    ]
    
    if args.daily_only:
        agg_args.append("--daily")
    elif args.monthly_only:
        agg_args.append("--monthly")
    elif args.yearly_only:
        agg_args.append("--yearly")
    elif args.daily:
        # Add daily alongside the default monthly + yearly
        agg_args.append("--daily")
        agg_args.append("--monthly")
        agg_args.append("--yearly")
    # If none specified, monthly + yearly will run (default behavior)
    
    # Override sys.argv and run
    sys.argv = ["aggregate_data.py"] + agg_args
    agg.main()


def full_pipeline(args):
    """Run download + aggregation."""
    print("\n" + "="*70)
    print("FULL PIPELINE: DOWNLOAD + AGGREGATE")
    print("="*70 + "\n")
    
    print("Step 1: Downloading weather data...")
    download_data(args)
    
    print("\nStep 2: Aggregating data...")
    aggregate_data(args)
    
    print("\n" + "="*70)
    print("PIPELINE COMPLETE!")
    print("="*70)


def main():
    parser = argparse.ArgumentParser(
        description="Weather Data Pipeline - Download and aggregate ERA5 weather data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Download data for all locations in the Excel file
  python main.py download
  
  # Download only recent years
  python main.py download --start-year 2020 --end-year 2022
  
  # Aggregate existing downloaded data
  python main.py aggregate
  
  # Run full pipeline
  python main.py full
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Download command
    download_parser = subparsers.add_parser("download", help="Download weather data")
    download_parser.add_argument(
        "--coordinates",
        type=str,
        default="data/coordenadas.xlsx",
        help="Path to Excel file with coordinates (default: data/coordenadas.xlsx)"
    )
    download_parser.add_argument(
        "--start-year",
        type=int,
        default=1950,
        help="Start year (default: 1950)"
    )
    download_parser.add_argument(
        "--end-year",
        type=int,
        default=2022,
        help="End year (default: 2022)"
    )
    download_parser.add_argument(
        "--output-dir",
        type=str,
        default="era5_data_fresh",
        help="Output directory (default: era5_data_fresh)"
    )
    download_parser.add_argument(
        "--parallel",
        type=int,
        default=2,
        help="Number of parallel downloads (default: 2)"
    )
    download_parser.add_argument(
        "--delay",
        type=int,
        default=3,
        help="Delay between requests in seconds (default: 3)"
    )
    download_parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip files that already exist"
    )
    download_parser.add_argument(
        "--search-valid-coords",
        action="store_true",
        default=True,
        help="Search for valid coordinates if download fails (default: True)"
    )
    
    # Aggregate command
    agg_parser = subparsers.add_parser("aggregate", help="Aggregate downloaded data")
    agg_parser.add_argument(
        "--output-dir",
        type=str,
        default="era5_data_fresh",
        help="Input directory with downloaded data (default: era5_data_fresh)"
    )
    agg_parser.add_argument(
        "--daily-output",
        type=str,
        default="era5_aggregated_daily.csv",
        help="Output file for daily data (default: era5_aggregated_daily.csv)"
    )
    agg_parser.add_argument(
        "--monthly-output",
        type=str,
        default="era5_aggregated_monthly.csv",
        help="Output file for monthly data (default: era5_aggregated_monthly.csv)"
    )
    agg_parser.add_argument(
        "--yearly-output",
        type=str,
        default="era5_aggregated_yearly.csv",
        help="Output file for yearly data (default: era5_aggregated_yearly.csv)"
    )
    agg_parser.add_argument(
        "--daily",
        action="store_true",
        help="Add daily aggregation alongside the default monthly + yearly"
    )
    agg_parser.add_argument(
        "--daily-only",
        action="store_true",
        help="Only generate daily aggregation"
    )
    agg_parser.add_argument(
        "--monthly-only",
        action="store_true",
        help="Only generate monthly aggregation"
    )
    agg_parser.add_argument(
        "--yearly-only",
        action="store_true",
        help="Only generate yearly aggregation"
    )
    
    # Full pipeline command
    full_parser = subparsers.add_parser("full", help="Run full pipeline (download + aggregate)")
    full_parser.add_argument(
        "--coordinates",
        type=str,
        default="data/coordenadas.xlsx",
        help="Path to Excel file with coordinates (default: data/coordenadas.xlsx)"
    )
    full_parser.add_argument(
        "--start-year",
        type=int,
        default=1950,
        help="Start year (default: 1950)"
    )
    full_parser.add_argument(
        "--end-year",
        type=int,
        default=2022,
        help="End year (default: 2022)"
    )
    full_parser.add_argument(
        "--output-dir",
        type=str,
        default="era5_data_fresh",
        help="Output directory (default: era5_data_fresh)"
    )
    full_parser.add_argument(
        "--parallel",
        type=int,
        default=2,
        help="Number of parallel downloads (default: 2)"
    )
    full_parser.add_argument(
        "--delay",
        type=int,
        default=3,
        help="Delay between requests in seconds (default: 3)"
    )
    full_parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip files that already exist"
    )
    full_parser.add_argument(
        "--search-valid-coords",
        action="store_true",
        default=True,
        help="Search for valid coordinates if download fails (default: True)"
    )
    full_parser.add_argument(
        "--daily-output",
        type=str,
        default="era5_aggregated_daily.csv",
        help="Output file for daily data"
    )
    full_parser.add_argument(
        "--monthly-output",
        type=str,
        default="era5_aggregated_monthly.csv",
        help="Output file for monthly data"
    )
    full_parser.add_argument(
        "--yearly-output",
        type=str,
        default="era5_aggregated_yearly.csv",
        help="Output file for yearly data"
    )
    full_parser.add_argument(
        "--daily",
        action="store_true",
        help="Add daily aggregation alongside the default monthly + yearly"
    )
    full_parser.add_argument(
        "--daily-only",
        action="store_true",
        help="Only generate daily aggregation"
    )
    full_parser.add_argument(
        "--monthly-only",
        action="store_true",
        help="Only generate monthly aggregation"
    )
    full_parser.add_argument(
        "--yearly-only",
        action="store_true",
        help="Only generate yearly aggregation"
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Execute the appropriate command
    if args.command == "download":
        download_data(args)
    elif args.command == "aggregate":
        aggregate_data(args)
    elif args.command == "full":
        full_pipeline(args)


if __name__ == "__main__":
    main()
