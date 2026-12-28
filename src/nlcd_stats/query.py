"""Query the NLCD raster for the land cover inside a geographic extent."""

from collections.abc import Iterator
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from affine import Affine
from rasterio.features import geometry_mask
from rasterio.windows import Window
from shapely.geometry import box

from nlcd_stats.land_cover import LandCover

DEFAULT_RASTER_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "Annual_NLCD_LndCov_2025_CU_C1V2"
    / "Annual_NLCD_LndCov_2025_CU_C1V2.tif"
)

# Band/channel that records the land-cover code in the NLCD tif.
LAND_COVER_BAND = 1

# Pixels per side of each read. A multiple of the raster's 512 px tiles, so no
# tile is decompressed twice.
WINDOW_SIZE = 4096

# Longest edge, in degrees (about 1 km), allowed before reprojecting.
MAX_EDGE_DEGREES = 0.01
M2_PER_KM2 = 1e6


def get_nlcd_stats(
    query_extent: gpd.GeoDataFrame,
    raster_path: str | Path = DEFAULT_RASTER_PATH,
) -> pd.DataFrame:
    """Measure how much of each land-cover class lies inside `query_extent`.

    A pixel counts, in full, if its center is inside any of the extent's
    polygons. Overlapping polygons are counted once. As an example, you can
    imagine that the `query_extent` records USA county polygons that fall within
    an area-of-interest. The return result then records the land-cover makeup of
    the given set of counties.

    Args:
        query_extent: Polygons in any coordinate system, for example
            `geopandas.read_file("extent.geojson")`.
        raster_path: The NLCD land-cover GeoTIFF.

    Returns:
        One row per class present, indexed by its numeric `code`, with columns
        `label`, `total_km2` and `percentage`. Percentages are of the extent's
        classified area: pixels with no data are left out.

    Raises:
        ValueError: The extent is empty, has no coordinate system, contains
            something other than polygons, or does not overlap the raster.
        FileNotFoundError: The raster is missing.
    """
    raster_path = Path(raster_path)
    if not raster_path.is_file():
        raise FileNotFoundError(
            f"NLCD raster not found at {raster_path}. See the README for where to download it."
        )

    with rasterio.open(raster_path) as raster:
        polygons = _to_crs(query_extent, raster.crs)

        land_cover_counts = np.zeros(256, dtype=np.int64)  # one slot per possible uint8 land-cover code
        for window, window_transform, nearby_window_polygons in _windows(raster, polygons):
            inside_mask = geometry_mask(
                nearby_window_polygons,
                out_shape=(window.height, window.width),
                transform=window_transform,
                all_touched=False,  # a pixel is inside if its center is
                invert=True,
            )
            if inside_mask.any():
                land_cover_counts += np.bincount(
                    raster.read(LAND_COVER_BAND, window=window)[inside_mask],
                    minlength=256)

        if raster.nodata is not None:
            land_cover_counts[int(raster.nodata)] = 0

        pixel_km2 = abs(raster.transform.determinant) / M2_PER_KM2

    present_codes = np.flatnonzero(land_cover_counts)
    if present_codes.size == 0:
        raise ValueError("The extent does not overlap any NLCD data (CONUS only).")

    present_counts = land_cover_counts[present_codes]
    return pd.DataFrame(
        {
            "label": [LandCover(code).label for code in present_codes],
            "total_km2": present_counts * pixel_km2,
            "percentage": 100 * present_counts / present_counts.sum(),
        },
        index=pd.Index(present_codes, name="code"),
    )


def _to_crs(extent: gpd.GeoDataFrame, crs: rasterio.crs.CRS) -> gpd.GeoSeries:
    """Validate the extent and return its polygons in the new coordinate system."""
    geometry = extent.geometry
    geometry = geometry[~geometry.is_empty].dropna()
    if geometry.empty:
        raise ValueError("The extent has no geometry.")
    if geometry.crs is None:
        raise ValueError("The extent has no coordinate system. GeoJSON normally uses EPSG:4326.")
    if not geometry.geom_type.isin(["Polygon", "MultiPolygon"]).all():
        found = ", ".join(sorted(geometry.geom_type.unique()))
        raise ValueError(f"The extent must contain only polygons, but it has: {found}.")

    # A straight line in one projection might be curved in another projection.
    # If the geometry has coordinates described in degrees, break up long edges in
    # the geometry so it bends correctly (more or less) in the new CRS.
    if geometry.crs.is_geographic:
        geometry = geometry.segmentize(MAX_EDGE_DEGREES)

    return geometry.to_crs(crs)


def _windows(
    raster: rasterio.DatasetReader, extent_polygons: gpd.GeoSeries
) -> Iterator[tuple[Window, Affine, gpd.GeoSeries]]:
    """Yield each window that polygons may touch, the window's transform, and those
    polygons that may touch a particular window.

    Reading window by window keeps memory flat however large the extent is, and
    skips the gaps between scattered polygons.
    """
    for row in range(0, raster.height, WINDOW_SIZE):
        for col in range(0, raster.width, WINDOW_SIZE):
            window = Window(
                col,
                row,
                min(WINDOW_SIZE, raster.width - col),
                min(WINDOW_SIZE, raster.height - row),
            )

            window_coords = raster.window_bounds(window)
            nearby_polygon_positions = extent_polygons.sindex.query(box(*window_coords))
            if nearby_polygon_positions.size:
                yield window, raster.window_transform(window), extent_polygons.iloc[nearby_polygon_positions]
