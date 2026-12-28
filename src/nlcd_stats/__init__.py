"""Land-cover statistics from the Annual National Land Cover Database (NLCD), and
irrigation statistics from the Landsat-based Irrigation Dataset (LANID)."""

from nlcd_stats.irrigation import Irrigation
from nlcd_stats.land_cover import LandCover
from nlcd_stats.query import (
    DEFAULT_LANID_RASTER_PATH,
    DEFAULT_RASTER_PATH,
    get_lanid_stats,
    get_nlcd_stats,
)

__all__ = [
    "DEFAULT_LANID_RASTER_PATH",
    "DEFAULT_RASTER_PATH",
    "Irrigation",
    "LandCover",
    "get_lanid_stats",
    "get_nlcd_stats",
]
