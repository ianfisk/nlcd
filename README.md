# NLCD query tool

Find out how much of each land-cover class is inside any area of the lower 48 states, using the 2025 [Annual NLCD](https://www.mrlc.gov/data).

- `src/nlcd_stats`: the query engine, usable from Python or the command line.
- `web`: a web app for building the query area by selecting counties.
- `src/nlcd_server`: a local server that runs the web app and the query engine together.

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

`data/usa_counties_sm.geojson` is in the repo. Queries also need the NLCD raster, which is not:

- 2025 NLCD (CONUS): https://www.mrlc.gov/data > Filter by "Annual NLCD" project and "Land Cover" product. Unzip it to `data/Annual_NLCD_LndCov_2025_CU_C1V2/`.
- USA Counties Census:
	- Detailed, large file: https://data.colorado.gov/dataset/USA-Census-Counties/avfq-hchr/about_data
	- Small file with coarser boundaries: https://gist.github.com/sdwfrost/d1c73f91dd9d175998ed166eb216994a

## Use

### Local server: select a query extent, get statistics

If running the local server, you can select a query extent and get stats instantly in your web browser:

```bash
nlcd-server
```

Open http://127.0.0.1:8000, select counties, and press **Get stats**.

### Command line: query NLCD for any GeoJSON

```bash
nlcd-stats query_extent.geojson
```

The file can be one exported from the web app or any GeoJSON of polygons.

### Python

```python
import geopandas as gpd
from nlcd_stats import LandCover, get_nlcd_stats

stats = get_nlcd_stats(gpd.read_file("query_extent.geojson"))
stats.loc[LandCover.CULTIVATED_CROPS, "total_km2"]
```

### How areas are measured

- A 30 m pixel counts, in full, if its center is inside the area. Overlapping polygons are counted once.
- Pixels with no data are left out, so percentages are shares of the classified area.
- The small county file has simplified boundaries. For a typical county its area is within about 0.4% of the official figure, but a few very small ones, such as Virginia's independent cities, are off by up to a third.

## Develop

```bash
pytest                    # Python tests; these do not need the NLCD raster

cd web
npm run dev               # live reload; run nlcd-server alongside it for the API
npm run check && npm test
```

## Publish the web app

`.github/workflows/pages.yml` deploys the web app to GitHub Pages on each push to `main` that changes it. In the GitHub repo, set **Settings > Pages > Source** to **GitHub Actions** first. The published page has no server, so it offers the GeoJSON export only.
