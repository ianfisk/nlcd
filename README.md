# NLCD query tool

Find out how much of each land-cover class is inside any area of the lower 48 states, using the 2025 [Annual NLCD](https://www.mrlc.gov/data), or how much of it is irrigated, using [LANID](https://zenodo.org/records/5548555) (defaults to 2020).

- `src/nlcd_stats`: query engine usable from Python or the command line.
- `web`: an easy-to-use web app interface for building the query area by selecting counties.
- `src/nlcd_server`: a local server that runs the web app and the query engine together.

The app deployed to GitHub pages allows you to create a query extent and download it as GeoJSON, but it is up to you to run `nlcd-stats query_extent.geojson` to get NLCD stats for the query.

If you check out this repo, download the datasets, and run the web app locally with `nlcd-server`, you can create a query and get NLCD stats immediately in your browser.

## Development Setup

```bash
conda env create -f environment.yml
conda activate nlcd
pip install --no-deps -e .
```

The web app also needs Node 22.12 or newer:

```bash
cd web
npm install
npm run build
```

### Data

`data/cb_2017_us_county_20m.geojson` is in the repo. Queries also need the raster of the dataset they use, which must be downloaded separately:

- 2025 NLCD (CONUS): https://www.mrlc.gov/data > Filter by "Annual NLCD" project and "Land Cover" product. Unzip it to `data/Annual_NLCD_LndCov_2025_CU_C1V2/`.
- LANID 2020 release (used by default): https://www.sciencebase.gov/catalog/item/63b5dbd9d34e92aad3caa517. Put this at `data/lanid2020.tif`.
- LANID irrigation maps, 2011-2017 releases: https://zenodo.org/records/5548555. These earlier years can be placed in `data/lanid2011-2017/` (naturally done as a result of unzipping the downloaded datasets) and queried with `--dataset lanid --raster <path_to_tif>`.
- USA Counties Census: `cb_2017_us_county_20m.geojson` downloaded from https://gist.github.com/sdwfrost/d1c73f91dd9d175998ed166eb216994a

Downloaded datasets should be placed in `data/` and unzipped there; further modifications to paths are generally not needed (on Mac). See `src/nlcd_stats/query.py` for the exact file paths that are loaded.

## Use

### Local server: select a query extent, get statistics

If running the local server, you can select a query extent and get stats instantly in your web browser:

```bash
cd web/ && npm install
```
Once to install web dependencies. Then

```bash
nlcd-server
```

to build the web app and start the query service. Open http://localhost:8000, select counties, choose a dataset, and press **Get stats**.

### Command line: query any GeoJSON

```bash
nlcd-stats query_extent.geojson                   # land cover, 2025
nlcd-stats query_extent.geojson --dataset lanid   # irrigation, 2020

# Another year: pass its raster
nlcd-stats query_extent.geojson --dataset lanid --raster data/lanid2011-2017/lanid2012.tif
```

The file can be one exported from the web app or any GeoJSON of polygons.

### Python

```python
import geopandas as gpd
from nlcd_stats import Irrigation, LandCover, get_lanid_stats, get_nlcd_stats

extent = gpd.read_file("query_extent.geojson")

land_cover = get_nlcd_stats(extent)
land_cover.loc[LandCover.CULTIVATED_CROPS, "total_km2"]

irrigation = get_lanid_stats(extent)  # 2020; pass raster_path for another year
irrigation.loc[Irrigation.IRRIGATED, "total_km2"]
```

### Measuring class extents

- A 30 m pixel counts, in full, if its center is inside the area. Overlapping polygons are counted once.
- Pixels with no data are left out, so percentages are shares of the classified area.
- Only classes found in the area get a row. An area without irrigation has no "Irrigated" row.
- LANID records everything that is not irrigated land as "Not irrigated", including water and areas outside of CONUS.
The 2020 LANID release tags `0` as `nodata`, so `get_lanid_stats` ignores `nodata` and treats `0` as "Not irrigated".
- `cb_2017_us_county_20m.geojson` has simplified county boundaries, so the areas can be a little off compared to official stats.

## Develop

```bash
pytest                    # Python tests; these do not need the rasters

cd web
npm run dev               # live reload for web app development
npm run check && npm test
```
