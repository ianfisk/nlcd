"""Query the NLCD and LANID rasters for the classes inside a geographic extent."""

from collections.abc import Iterator
from contextlib import contextmanager
import math
from pathlib import Path
import threading

import geopandas as gpd
import numpy as np
import pandas as pd
import pyproj
import rasterio
import shapely
from affine import Affine
from rasterio.features import geometry_mask
from rasterio.windows import Window
from shapely.geometry import box

from nlcd_stats.class_code import ClassCode
from nlcd_stats.irrigation import Irrigation
from nlcd_stats.land_cover import LandCover

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DEFAULT_RASTER_PATH = (
    DATA_DIR / "Annual_NLCD_LndCov_2025_CU_C1V2" / "Annual_NLCD_LndCov_2025_CU_C1V2.tif"
)
DEFAULT_LANID_RASTER_PATH = DATA_DIR / "lanid2020.tif"

# Band/channel that records the class code in the NLCD and LANID tifs.
CLASS_BAND = 1

# Pixels per side of each read. A multiple of the rasters' tile sizes (512 px for
# NLCD, 128 px for LANID), so no tile is decompressed twice.
WINDOW_SIZE = 4096

# Longest edge, in degrees (about 1 km), allowed before reprojecting.
MAX_EDGE_DEGREES = 0.01
M2_PER_KM2 = 1e6

_PROJ_NETWORK_LOCK = threading.Lock()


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

    Edge segmentization before reprojection only runs when `query_extent` uses a
    geographic (degree-based) CRS; projected extents are reprojected without
    densifying long straight edges.

    Args:
        query_extent: Polygons in any coordinate system, for example
            `geopandas.read_file("extent.geojson")`.
        raster_path: The NLCD land-cover GeoTIFF. Must store `uint8` class codes
            (0–255) in a projected CRS with meter units (equal-area for accurate
            `total_km2`).

    Returns:
        One row per class present, indexed by its numeric `code`, with columns
        `label`, `total_km2` and `percentage`. Percentages are of the extent's
        classified area: pixels with no data are left out.

    Raises:
        ValueError: The extent is empty, has no coordinate system, contains
            something other than polygons, or does not overlap the raster; or
            the raster is not `uint8`, lacks a projected CRS in meters, or
            contains codes outside `LandCover`.
        FileNotFoundError: The raster is missing.
    """
    return _get_class_stats(query_extent, raster_path, LandCover)


def get_lanid_stats(
    query_extent: gpd.GeoDataFrame,
    raster_path: str | Path = DEFAULT_LANID_RASTER_PATH,
) -> pd.DataFrame:
    """Measure how much irrigated and non-irrigated land lies inside `query_extent`.

    Works like `get_nlcd_stats`, on the LANID irrigation maps (requiring the
    same `uint8` class values and projected meter-unit CRS, and applying edge
    segmentization only to geographic extents). LANID covers the lower 48 states
    but does not mark where they end: water, Canada and Mexico are all recorded
    as "Not irrigated".

    The raster's `nodata` metadata is ignored because some LANID releases
    (such as `lanid2020.tif`) tag `0` as `nodata` even though `0` encodes
    "Not irrigated".

    Args:
        query_extent: Polygons in any coordinate system.
        raster_path: The LANID GeoTIFF of the year to query. Defaults to 2020.

    Returns:
        One row per class present, in the same form as `get_nlcd_stats`. An
        extent without irrigation has no "Irrigated" row.

    Raises:
        ValueError, FileNotFoundError: As for `get_nlcd_stats`.
    """
    return _get_class_stats(query_extent, raster_path, Irrigation, ignore_nodata=True)


def _validate_raster(raster: rasterio.DatasetReader, raster_path: Path) -> None:
    """Validate assumptions required by the class-counting and area logic."""
    dtype = raster.dtypes[CLASS_BAND - 1]
    if dtype != "uint8":
        raise ValueError(
            f"{raster_path.name} must have uint8 class values, but has {dtype}."
        )
    if raster.crs is None:
        raise ValueError(f"{raster_path.name} has no coordinate system.")
    if not raster.crs.is_projected or not math.isclose(
        raster.crs.linear_units_factor[1], 1.0
    ):
        raise ValueError(
            f"{raster_path.name} must use a projected coordinate system in meters, "
            f"not {raster.crs}."
        )


def _get_class_stats(
    query_extent: gpd.GeoDataFrame,
    raster_path: str | Path,
    classes: type[ClassCode],
    *,
    ignore_nodata: bool = False,
) -> pd.DataFrame:
    """Measure how much of each of the raster's `classes` lies inside `query_extent`.

    Expects `uint8` class codes (0–255) and a projected CRS with meter units.
    """
    raster_path = Path(raster_path)
    if not raster_path.is_file():
        raise FileNotFoundError(
            f"Raster not found at {raster_path}. See the README for where to download it."
        )

    with rasterio.open(raster_path) as raster:
        _validate_raster(raster, raster_path)
        polygons = _to_crs(query_extent, raster.crs)

        class_counts = np.zeros(256, dtype=np.int64)  # one slot per possible uint8 class code
        for window, window_transform, nearby_window_polygons in _windows(raster, polygons):
            inside_mask = geometry_mask(
                nearby_window_polygons,
                out_shape=(window.height, window.width),
                transform=window_transform,
                all_touched=False,  # a pixel is inside if its center is
                invert=True,
            )
            if inside_mask.any():
                class_counts += np.bincount(
                    raster.read(CLASS_BAND, window=window)[inside_mask],
                    minlength=256)

        if (
            not ignore_nodata
            and raster.nodata is not None
            and math.isfinite(raster.nodata)
            and float(raster.nodata).is_integer()
            and 0 <= raster.nodata <= 255
        ):
            class_counts[int(raster.nodata)] = 0

        pixel_km2 = abs(raster.transform.determinant) / M2_PER_KM2

    present_codes = np.flatnonzero(class_counts)
    if present_codes.size == 0:
        raise ValueError("The extent does not overlap any data in the raster (CONUS only).")
    unknown_codes = set(present_codes) - set(classes)
    if unknown_codes:
        raise ValueError(
            f"{raster_path.name} has codes that are not {classes.__name__} classes. "
            "Is it a raster from another dataset?"
        )

    present_counts = class_counts[present_codes]
    return pd.DataFrame(
        {
            "label": [classes(code).label for code in present_codes],
            "total_km2": present_counts * pixel_km2,
            "percentage": 100 * present_counts / present_counts.sum(),
        },
        index=pd.Index(present_codes, name="code"),
    )


def _to_crs(extent: gpd.GeoDataFrame, crs: rasterio.crs.CRS) -> gpd.GeoSeries:
    """Validate the extent and return its polygons in the new coordinate system.

    Only geographic (degree-based) extents are segmentized before reprojection;
    projected extents with long straight edges are reprojected vertex-by-vertex.
    """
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

    # Do not use `geometry.to_crs` directly: it may reuse a transformer made while the network was on,
    # which could return infinite coordinates if a correction-grid download failed.
    with _proj_network_off():
        transformer = pyproj.Transformer.from_crs(geometry.crs, crs, always_xy=True)
        projected = shapely.transform(geometry.array, transformer.transform, interleaved=False)

    return gpd.GeoSeries(projected, index=geometry.index, crs=crs)


@contextmanager
def _proj_network_off() -> Iterator[None]:
    """Keep PROJ from downloading datum-correction grids, which conda allows by default.

    When a download fails, PROJ returns infinite coordinates instead of an error.
    The corrections are 1-2 m, too small to matter for 30 m pixels, so just skip it in
    this project.
    """
    # Guard pyproj.network toggle in case a caller enables PROJ's global context.
    with _PROJ_NETWORK_LOCK:
        was_enabled = pyproj.network.is_network_enabled()
        pyproj.network.set_network_enabled(False)
        try:
            yield
        finally:
            pyproj.network.set_network_enabled(was_enabled)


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
