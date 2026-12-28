import argparse
import sys
from pathlib import Path

import geopandas as gpd
from pyogrio.errors import DataSourceError

from nlcd_stats.query import get_nlcd_stats


def main() -> int:
    """Command line: print land-cover statistics for a GeoJSON file.

    nlcd-stats query_extent.geojson
    """

    parser = argparse.ArgumentParser(
        prog="nlcd-stats",
        description="Report how much of each NLCD land-cover class is inside a GeoJSON extent.",
    )
    parser.add_argument("extent", type=Path, help="GeoJSON file containing polygons")
    args = parser.parse_args()

    if not args.extent.is_file():
        parser.error(f"file not found: {args.extent}")
    try:
        stats = get_nlcd_stats(gpd.read_file(args.extent))
    except (DataSourceError, FileNotFoundError, ValueError) as error:
        print(f"nlcd-stats: {error}", file=sys.stderr)
        return 1

    print(
        stats.to_string(
            formatters={"total_km2": "{:,.2f}".format, "percentage": "{:.2f}".format}
        )
    )
    print(f"\nTotal: {stats['total_km2'].sum():,.2f} km²")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
