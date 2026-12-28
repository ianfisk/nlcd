"""Land-cover statistics from the Annual National Land Cover Database (NLCD)."""

from nlcd_stats.land_cover import LandCover
from nlcd_stats.query import DEFAULT_RASTER_PATH, get_nlcd_stats

__all__ = ["DEFAULT_RASTER_PATH", "LandCover", "get_nlcd_stats"]
