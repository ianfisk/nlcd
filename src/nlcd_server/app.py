"""FastAPI app serving the web app and a small API for querying NLCD and LANID."""

from pathlib import Path
from typing import Any, Literal

import geopandas as gpd
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from nlcd_stats import get_lanid_stats, get_nlcd_stats

WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


class FeatureCollection(BaseModel):
    """A GeoJSON FeatureCollection in longitude/latitude, as RFC 7946 requires."""

    type: Literal["FeatureCollection"]
    features: list[dict[str, Any]]


class ClassStats(BaseModel):
    code: int
    label: str
    total_km2: float
    percentage: float


app = FastAPI(title="NLCD stats")


@app.get("/api/health")
def health() -> dict[str, str]:
    """Lets the web app tell this server apart from a static host."""
    return {"status": "ok"}


# A plain `def`, so FastAPI runs the slow query in a worker thread.
@app.post("/api/stats")
def stats(
    query_extent: FeatureCollection, dataset: Literal["nlcd", "lanid"] = "nlcd"
) -> list[ClassStats]:
    if not query_extent.features:
        raise HTTPException(422, "The extent has no features.")
    try:
        extent = gpd.GeoDataFrame.from_features(query_extent.features, crs="EPSG:4326")
    except Exception as error:  # shapely and geopandas raise many types on bad GeoJSON
        raise HTTPException(422, "The extent is not valid GeoJSON.") from error

    get_stats = get_lanid_stats if dataset == "lanid" else get_nlcd_stats
    try:
        result = get_stats(extent)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(503, str(error)) from error
    return [ClassStats(**row) for row in result.reset_index().to_dict("records")]


# Mounted last, so it only receives paths the API did not match.
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True))
else:

    @app.get("/")
    def not_built() -> PlainTextResponse:
        return PlainTextResponse(
            "The web app has not been built. Run `npm install` and `npm run build` in web/, "
            "then restart this server.",
            status_code=503,
        )


def main() -> None:
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
