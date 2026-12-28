from pathlib import Path

import numpy as np
import pytest
import rasterio
from affine import Affine

# The projection of the real raster (Albers equal-area, WGS 84).
NLCD_CRS = (
    "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=23 +lon_0=-96 +x_0=0 +y_0=0 +datum=WGS84 +units=m"
)
CODES = [11, 21, 41, 82, 95]  # the land-cover codes in the fake raster
NODATA = 250
NODATA_COLS = 20  # columns of NoData on the right
TEST_RASTER_SZ_PX = 200
PX_SIZE = 30  # meters per side; 6000m total size.
ORIGIN = (-3000.0, 1_903_000.0)  # upper left corner, in eastern Nebraska


@pytest.fixture
def raster_path(tmp_path: Path) -> Path:
    """A 6 km x 6 km raster of random classes, with a strip of NoData on the right."""
    codes = np.array(CODES, dtype=np.uint8)
    pixels = np.random.default_rng(0).choice(codes, size=(TEST_RASTER_SZ_PX, TEST_RASTER_SZ_PX))
    pixels[:, -NODATA_COLS:] = NODATA

    path = tmp_path / "nlcd.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=TEST_RASTER_SZ_PX,
        height=TEST_RASTER_SZ_PX,
        count=1,
        dtype="uint8",
        crs=NLCD_CRS,
        transform=Affine(PX_SIZE, 0, ORIGIN[0], 0, -PX_SIZE, ORIGIN[1]),
        nodata=NODATA,
    ) as raster:
        raster.write(pixels, 1)
    return path
