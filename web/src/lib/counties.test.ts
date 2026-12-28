import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  countiesAlong,
  countyName,
  indexCounties,
  isInConus,
  toExtent,
  type County,
} from "./counties";

const allCounties: County[] = JSON.parse(
  readFileSync(
    new URL("../../../data/cb_2017_us_county_20m.geojson", import.meta.url),
    "utf8"
  )
).features;
const counties = allCounties.filter(isInConus);
const index = indexCounties(counties);
const names = (found: County[]) => found.map(countyName).sort();

// Places to test, as [longitude, latitude].
const IN_LARIMER = [-105.5, 40.6];
const IN_JACKSON = [-106.3, 40.6]; // west of Larimer
const IN_LOGAN = [-103.5, 40.6]; // east of Larimer, with Weld in between
const WEST_OF_MANASSAS = [-77.6, 38.75];
const EAST_OF_MANASSAS = [-77.35, 38.75];
const IN_ATLANTIC = [-60, 30];
const ELSEWHERE_IN_ATLANTIC = [-61, 31];

const LARIMER_GEOID = "08069";
const WELD_GEOID = "08123";

// FIPS codes of the places in the county file that are outside CONUS.
const ALASKA = "02";
const HAWAII = "15";
const PUERTO_RICO = "72";

const CONUS_STATES_AND_DC = 49;

describe("countiesAlong", () => {
  it("finds the single county under a point", () => {
    const found = names(countiesAlong(index, IN_LARIMER, IN_LARIMER));

    expect(found).toEqual(["Larimer, CO"]);
  });

  it("finds every county a stroke crosses, not only those at its ends", () => {
    const found = names(countiesAlong(index, IN_JACKSON, IN_LOGAN));

    expect(found).toEqual([
      "Jackson, CO",
      "Larimer, CO",
      "Logan, CO",
      "Weld, CO",
    ]);
  });

  it("finds a small county that a stroke passes right over", () => {
    // Manassas is a small independent city surrounded by Prince William County.
    const found = names(
      countiesAlong(index, WEST_OF_MANASSAS, EAST_OF_MANASSAS)
    );

    expect(found).toContain("Manassas (city), VA");
    expect(found).toContain("Prince William, VA");
  });

  it("finds no counties in the ocean", () => {
    const found = countiesAlong(index, IN_ATLANTIC, ELSEWHERE_IN_ATLANTIC);

    expect(found).toEqual([]);
  });

  it("finds a multi-part county from an edge of any of its parts", () => {
    const multi = index.filter(
      ({ county }) => county.geometry.type === "MultiPolygon"
    );
    const parts = multi.flatMap(({ county }) =>
      (county.geometry.coordinates as number[][][][]).map((polygon) => ({
        county,
        polygon,
      }))
    );

    const results = parts.map(({ county, polygon }) => {
      const [outline] = polygon;
      const [edgeStart, edgeEnd] = outline;
      return { county, found: countiesAlong(index, edgeStart, edgeEnd) };
    });

    expect(multi.length).toBeGreaterThan(0);
    for (const { county, found } of results) expect(found).toContain(county);
  });
});

describe("isInConus", () => {
  const states = (found: County[]) =>
    new Set(found.map((county) => county.properties.STATEFP));

  it("excludes only Alaska, Hawaii and Puerto Rico", () => {
    const outside = allCounties.filter((county) => !isInConus(county));

    expect(states(outside)).toEqual(new Set([ALASKA, HAWAII, PUERTO_RICO]));
  });

  it("keeps the 48 states and DC", () => {
    const inside = allCounties.filter(isInConus);

    expect(states(inside).size).toBe(CONUS_STATES_AND_DC);
  });
});

describe("countyName", () => {
  it("ends every name with a two-letter state code", () => {
    const found = counties.map(countyName);

    for (const name of found) {
      expect(name).toMatch(/, [A-Z]{2}$/);
    }
  });

  it("gives every CONUS county and independent city a unique name", () => {
    const found = counties.map(countyName);

    expect(new Set(found).size).toBe(found.length);
  });
});

describe("toExtent", () => {
  it("returns only the selected counties, as a FeatureCollection", () => {
    const selected = new Set([LARIMER_GEOID, WELD_GEOID]);

    const extent = toExtent(counties, selected);

    expect(extent.type).toBe("FeatureCollection");
    expect(names(extent.features)).toEqual(["Larimer, CO", "Weld, CO"]);
  });
});
