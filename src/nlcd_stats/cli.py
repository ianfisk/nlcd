import argparse
import sys
from pathlib import Path

import geopandas as gpd
from pyogrio.errors import DataSourceError
from rasterio.errors import RasterioIOError

from nlcd_stats.query import (
    DEFAULT_LANID_RASTER_PATH,
    DEFAULT_RASTER_PATH,
    get_lanid_stats,
    get_nlcd_stats,
)

# Each dataset's query function and the raster it reads by default.
DATASETS = {
    "nlcd": (get_nlcd_stats, DEFAULT_RASTER_PATH),
    "lanid": (get_lanid_stats, DEFAULT_LANID_RASTER_PATH),
}


def main() -> int:
    """Command line: print land-cover or irrigation statistics for a GeoJSON file.

    nlcd-stats query_extent.geojson
    nlcd-stats query_extent.geojson --dataset lanid
    nlcd-stats query_extent.geojson --dataset lanid --raster data/lanid2011-2017/lanid2012.tif
    """

    parser = argparse.ArgumentParser(
        prog="nlcd-stats",
        description="Report how much of each land-cover or irrigation class is inside a GeoJSON extent.",
    )
    parser.add_argument("extent", type=Path, help="GeoJSON file containing polygons")
    parser.add_argument(
        "--dataset",
        choices=DATASETS,
        default="nlcd",
        help="nlcd: land cover, 2025 (the default); lanid: irrigation, 2017",
    )
    parser.add_argument(
        "--raster",
        type=Path,
        help="GeoTIFF to read instead of the dataset's default, for example another year's",
    )
    args = parser.parse_args()

    if not args.extent.is_file():
        parser.error(f"file not found: {args.extent}")
    get_stats, default_raster_path = DATASETS[args.dataset]
    try:
        stats = get_stats(gpd.read_file(args.extent), args.raster or default_raster_path)
    except (DataSourceError, FileNotFoundError, RasterioIOError, ValueError) as error:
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
