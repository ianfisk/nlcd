from pathlib import Path

import numpy as np
import pytest
import rasterio
from affine import Affine

# The projection of the real raster (Albers equal-area, WGS 84).
NLCD_CRS = (
    "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=23 +lon_0=-96 +x_0=0 +y_0=0 +datum=WGS84 +units=m"
)
LANID_CRS = "EPSG:5070"  # the same projection, but on the NAD83 datum
CODES = [11, 21, 41, 82, 95]  # the land-cover codes in the fake raster
LANID_CODES = [0, 1]
NODATA = 250
NODATA_COLS = 20  # columns of NoData on the right
TEST_RASTER_SZ_PX = 200
PX_SIZE = 30  # meters per side; 6000m total size.
ORIGIN = (-3000.0, 1_903_000.0)  # upper left corner, in eastern Nebraska


def random_pixels(codes: list[int]) -> np.ndarray:
    size = (TEST_RASTER_SZ_PX, TEST_RASTER_SZ_PX)
    return np.random.default_rng(0).choice(np.array(codes, dtype=np.uint8), size=size)


def write_raster(path: Path, pixels: np.ndarray, crs: str, nodata: int | None) -> Path:
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=TEST_RASTER_SZ_PX,
        height=TEST_RASTER_SZ_PX,
        count=1,
        dtype="uint8",
        crs=crs,
        transform=Affine(PX_SIZE, 0, ORIGIN[0], 0, -PX_SIZE, ORIGIN[1]),
        nodata=nodata,
    ) as raster:
        raster.write(pixels, 1)
    return path


@pytest.fixture
def raster_path(tmp_path: Path) -> Path:
    """A 6 km x 6 km raster of random NLCD classes, with a strip of NoData on the right."""
    pixels = random_pixels(CODES)
    pixels[:, -NODATA_COLS:] = NODATA
    return write_raster(tmp_path / "nlcd.tif", pixels, NLCD_CRS, NODATA)


@pytest.fixture
def lanid_raster_path(tmp_path: Path) -> Path:
    """The same area as `raster_path`, as random irrigation classes without NoData."""
    return write_raster(tmp_path / "lanid.tif", random_pixels(LANID_CODES), LANID_CRS, None)
