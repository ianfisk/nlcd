import sys

import geopandas as gpd
import pytest
from conftest import NLCD_CRS, ORIGIN
from shapely.geometry import box

from nlcd_stats import Irrigation, LandCover, cli, get_lanid_stats, get_nlcd_stats

LON_LAT_CRS = "EPSG:4326"
X, Y = ORIGIN
SQUARE_METERS = 3000  # length of the square's sides
SQUARE = box(X, Y - SQUARE_METERS, X + SQUARE_METERS, Y)


@pytest.fixture
def extent_path(tmp_path):
    path = tmp_path / "extent.geojson"
    gpd.GeoDataFrame(geometry=[SQUARE], crs=NLCD_CRS).to_crs(LON_LAT_CRS).to_file(path)
    return path


@pytest.fixture
def run_cli(raster_path, lanid_raster_path, monkeypatch):
    """Run `nlcd-stats` with the given arguments, reading the fake rasters by default."""
    monkeypatch.setitem(cli.DATASETS, "nlcd", (get_nlcd_stats, raster_path))
    monkeypatch.setitem(cli.DATASETS, "lanid", (get_lanid_stats, lanid_raster_path))

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["nlcd-stats", *map(str, args)])
        return cli.main()

    return run


def test_reports_land_cover_by_default(run_cli, extent_path, capsys):
    exit_code = run_cli(extent_path)

    output = capsys.readouterr().out
    assert exit_code == 0
    assert LandCover.OPEN_WATER.label in output  # Water is always present, given the fixed random seed.
    assert Irrigation.IRRIGATED.label not in output


def test_reports_irrigation_for_the_lanid_dataset(run_cli, extent_path, capsys):
    exit_code = run_cli(extent_path, "--dataset", "lanid")

    output = capsys.readouterr().out
    assert exit_code == 0
    assert Irrigation.IRRIGATED.label in output
    assert LandCover.OPEN_WATER.label not in output


def test_raster_option_replaces_the_default_raster(run_cli, extent_path, tmp_path, capsys):
    other_raster_path = tmp_path / "another_year.tif"

    exit_code = run_cli(extent_path, "--dataset", "lanid", "--raster", other_raster_path)

    assert exit_code == 1
    assert other_raster_path.name in capsys.readouterr().err


def test_explains_when_the_raster_is_from_another_dataset(
    run_cli, extent_path, lanid_raster_path, capsys
):
    exit_code = run_cli(extent_path, "--raster", lanid_raster_path)

    assert exit_code == 1
    assert "another dataset" in capsys.readouterr().err
