import booleanIntersects from "@turf/boolean-intersects";
import type {
  Feature,
  FeatureCollection,
  LineString,
  MultiPolygon,
  Point,
  Polygon,
  Position,
} from "geojson";
import countiesUrl from "../../../data/cb_2017_us_county_20m.geojson?url";

export interface CountyProperties {
  GEOID: string;
  NAME: string;
  STATEFP: string;
  LSAD: string;
}

export type County = Feature<Polygon | MultiPolygon, CountyProperties>;

/** A county plus its [west, south, east, north] bounds, for quick rejection in hit tests. */
export interface IndexedCounty {
  county: County;
  bounds: [number, number, number, number];
}

/**
 * The conterminous US (CONUS), by FIPS code: the area the NLCD raster covers.
 * The county file also has Alaska, Hawaii and Puerto Rico, which the app ignores.
 */
// prettier-ignore
const CONUS_STATES: Record<string, string> = {
  '01': 'AL', '04': 'AZ', '05': 'AR', '06': 'CA', '08': 'CO', '09': 'CT', '10': 'DE',
  '11': 'DC', '12': 'FL', '13': 'GA', '16': 'ID', '17': 'IL', '18': 'IN', '19': 'IA',
  '20': 'KS', '21': 'KY', '22': 'LA', '23': 'ME', '24': 'MD', '25': 'MA', '26': 'MI', '27': 'MN',
  '28': 'MS', '29': 'MO', '30': 'MT', '31': 'NE', '32': 'NV', '33': 'NH', '34': 'NJ', '35': 'NM',
  '36': 'NY', '37': 'NC', '38': 'ND', '39': 'OH', '40': 'OK', '41': 'OR', '42': 'PA', '44': 'RI',
  '45': 'SC', '46': 'SD', '47': 'TN', '48': 'TX', '49': 'UT', '50': 'VT', '51': 'VA', '53': 'WA',
  '54': 'WV', '55': 'WI', '56': 'WY',
};

const INDEPENDENT_CITY_LSAD = "25";

/** Load the CONUS counties. */
export async function loadCounties(): Promise<County[]> {
  const response = await fetch(countiesUrl);
  if (!response.ok)
    throw new Error(`The county file returned ${response.status}.`);
  const collection = (await response.json()) as FeatureCollection<
    Polygon | MultiPolygon,
    CountyProperties
  >;
  return collection.features.filter(isInConus);
}

export function isInConus(county: County): boolean {
  return county.properties.STATEFP in CONUS_STATES;
}

export function countyName({ properties }: County): string {
  const suffix = properties.LSAD === INDEPENDENT_CITY_LSAD ? " (city)" : "";
  return `${properties.NAME}${suffix}, ${CONUS_STATES[properties.STATEFP]}`;
}

export function indexCounties(counties: County[]): IndexedCounty[] {
  return counties.map((county) => {
    const { type, coordinates } = county.geometry;
    const rings = type === "Polygon" ? coordinates : coordinates.flat();
    const bounds: IndexedCounty["bounds"] = [
      Infinity,
      Infinity,
      -Infinity,
      -Infinity,
    ];
    for (const [x, y] of rings.flat()) {
      bounds[0] = Math.min(bounds[0], x);
      bounds[1] = Math.min(bounds[1], y);
      bounds[2] = Math.max(bounds[2], x);
      bounds[3] = Math.max(bounds[3], y);
    }
    return { county, bounds };
  });
}

/**
 * The counties touched by a straight stroke between two longitude/latitude
 * points. Testing the whole stroke, not just its ends, means a fast drag does
 * not jump over small counties.
 */
export function countiesAlong(
  counties: IndexedCounty[],
  from: Position,
  to: Position
): County[] {
  const isPoint = from[0] === to[0] && from[1] === to[1];
  const stroke: Point | LineString = isPoint
    ? { type: "Point", coordinates: from }
    : { type: "LineString", coordinates: [from, to] };
  const west = Math.min(from[0], to[0]);
  const east = Math.max(from[0], to[0]);
  const south = Math.min(from[1], to[1]);
  const north = Math.max(from[1], to[1]);

  return counties
    .filter(
      ({ bounds: [w, s, e, n] }) =>
        w <= east && e >= west && s <= north && n >= south
    )
    .filter(({ county }) => booleanIntersects(stroke, county))
    .map(({ county }) => county);
}

export function toExtent(
  counties: County[],
  selected: ReadonlySet<string>
): FeatureCollection<Polygon | MultiPolygon, CountyProperties> {
  return {
    type: "FeatureCollection",
    features: counties.filter((county) =>
      selected.has(county.properties.GEOID)
    ),
  };
}
