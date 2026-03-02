"""
Check which locations required coordinate adjustments during download.

This script scans the downloaded data directory for coordinate_adjustment.txt files
and displays a summary of all adjustments made.
"""

import argparse
from pathlib import Path
import pandas as pd


def check_adjustments(data_dir):
    """
    Check all locations for coordinate adjustments.
    
    Args:
        data_dir: Directory containing location subdirectories
    """
    data_path = Path(data_dir)
    
    if not data_path.exists():
        print(f"❌ Error: Directory {data_dir} does not exist")
        return
    
    adjustments = []
    
    # Scan all location directories
    for location_dir in data_path.iterdir():
        if not location_dir.is_dir() or location_dir.name.startswith('_'):
            continue
        
        adjustment_file = location_dir / "coordinate_adjustment.txt"
        
        if adjustment_file.exists():
            # Read the adjustment info
            with open(adjustment_file, 'r') as f:
                lines = f.readlines()
            
            location_id = location_dir.name
            original = lines[0].split(': ')[1].strip() if len(lines) > 0 else "N/A"
            adjusted = lines[1].split(': ')[1].strip() if len(lines) > 1 else "N/A"
            distance = lines[2].split(': ')[1].strip() if len(lines) > 2 else "N/A"
            
            adjustments.append({
                'location_id': location_id,
                'original': original,
                'adjusted': adjusted,
                'distance_km': distance.replace(' km', '') if ' km' in distance else distance
            })
    
    if not adjustments:
        print(f"\n✅ No coordinate adjustments were needed!")
        print(f"   All {len(list(data_path.glob('*')))} locations downloaded successfully with original coordinates.")
        return
    
    # Display results
    print(f"\n{'='*80}")
    print(f"COORDINATE ADJUSTMENTS SUMMARY")
    print(f"{'='*80}")
    print(f"Total locations scanned: {len(list(data_path.glob('*')))}")
    print(f"Locations requiring adjustment: {len(adjustments)}")
    print(f"\n{'Location':<15} {'Original Coordinates':<30} {'Adjusted Coordinates':<30} {'Distance'}")
    print(f"{'-'*15} {'-'*30} {'-'*30} {'-'*10}")
    
    for adj in sorted(adjustments, key=lambda x: float(x['distance_km']) if x['distance_km'] != 'N/A' else 0):
        print(f"{adj['location_id']:<15} {adj['original']:<30} {adj['adjusted']:<30} {adj['distance_km']} km")
    
    # Save to CSV
    df = pd.DataFrame(adjustments)
    output_file = 'coordinate_adjustments_summary.csv'
    df.to_csv(output_file, index=False)
    print(f"\n💾 Detailed summary saved to: {output_file}")
    print(f"{'='*80}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Check which locations required coordinate adjustments"
    )
    parser.add_argument(
        "--data-dir",
        type=str,
        default="era5_data_fresh",
        help="Data directory to check (default: era5_data_fresh)"
    )
    
    args = parser.parse_args()
    check_adjustments(args.data_dir)


if __name__ == "__main__":
    main()
