import type { Feature, FeatureCollection, MultiPolygon, Polygon, Position } from 'geojson';
import type { County, CountyProperties } from './counties';

export type PolygonFeature = Feature<Polygon | MultiPolygon>;
export type LonLatBounds = [[number, number], [number, number]];

export type ParsedExtent =
  | { kind: 'counties'; geoids: Set<string>; bounds: LonLatBounds }
  | { kind: 'custom'; features: PolygonFeature[]; bounds: LonLatBounds };

/** Approximate lon/lat bounds of the conterminous US (CONUS) with a small margin. */
export const CONUS_LON_LAT_BOUNDS: LonLatBounds = [
  [-125, 24],
  [-66, 50],
];

const ALLOWED_CRS_NAMES = new Set([
  'urn:ogc:def:crs:ogc:1.3:crs84',
  'ogc:1.3:crs84',
  'crs84',
  'epsg:4326',
  'urn:ogc:def:crs:epsg::4326',
  'urn:ogc:def:crs:epsg:4326',
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function validateCrs(crs: unknown): void {
  if (crs === undefined || crs === null) return;
  if (
    !isRecord(crs) ||
    crs.type !== 'name' ||
    !isRecord(crs.properties) ||
    typeof crs.properties.name !== 'string'
  ) {
    throw new Error('Unsupported `crs` field. Use WGS84 longitude/latitude (EPSG:4326 / CRS84).');
  }
  if (!ALLOWED_CRS_NAMES.has(crs.properties.name.trim().toLowerCase())) {
    throw new Error(
      `Unsupported coordinate system "${crs.properties.name}". Use WGS84 longitude/latitude (EPSG:4326 / CRS84).`,
    );
  }
}

function validatePosition(pos: unknown): asserts pos is Position {
  if (
    !Array.isArray(pos) ||
    pos.length < 2 ||
    typeof pos[0] !== 'number' ||
    typeof pos[1] !== 'number' ||
    !Number.isFinite(pos[0]) ||
    !Number.isFinite(pos[1])
  ) {
    throw new Error('Coordinates must be finite [longitude, latitude] numbers.');
  }
  const [lon, lat] = pos;
  const [[west, south], [east, north]] = CONUS_LON_LAT_BOUNDS;
  if (lon < west || lon > east || lat < south || lat > north) {
    throw new Error(
      `Coordinates [${lon}, ${lat}] are outside the CONUS bounds ([${west}, ${east}] × [${south}, ${north}]).`,
    );
  }
}

function validatePolygonRings(rings: unknown): void {
  if (!Array.isArray(rings) || rings.length === 0) {
    throw new Error('Polygon geometry has no rings.');
  }
  for (const ring of rings) {
    if (!Array.isArray(ring) || ring.length < 4) {
      throw new Error('Polygon ring must contain at least 4 positions.');
    }
    for (const pos of ring) {
      validatePosition(pos);
    }
  }
}

function validatePolygonFeature(item: unknown, index: number): PolygonFeature {
  if (!isRecord(item) || item.type !== 'Feature') {
    throw new Error(`Item ${index + 1} is not a GeoJSON Feature.`);
  }
  const geometry = item.geometry;
  if (!isRecord(geometry) || (geometry.type !== 'Polygon' && geometry.type !== 'MultiPolygon')) {
    const found = isRecord(geometry) && typeof geometry.type === 'string' ? geometry.type : 'missing';
    throw new Error(`Feature ${index + 1} must be a Polygon or MultiPolygon (got ${found}).`);
  }
  if (geometry.type === 'Polygon') {
    validatePolygonRings(geometry.coordinates);
  } else {
    if (!Array.isArray(geometry.coordinates) || geometry.coordinates.length === 0) {
      throw new Error(`Feature ${index + 1} MultiPolygon geometry has no polygons.`);
    }
    for (const polygon of geometry.coordinates) {
      validatePolygonRings(polygon);
    }
  }
  return item as unknown as PolygonFeature;
}

/** Compute [[west, south], [east, north]] bounds across polygon features. */
export function extentBounds(features: PolygonFeature[]): LonLatBounds {
  let west = Infinity;
  let south = Infinity;
  let east = -Infinity;
  let north = -Infinity;

  for (const feature of features) {
    const { type, coordinates } = feature.geometry;
    const rings = type === 'Polygon' ? coordinates : coordinates.flat();
    for (const [lon, lat] of rings.flat()) {
      if (lon < west) west = lon;
      if (lat < south) south = lat;
      if (lon > east) east = lon;
      if (lat > north) north = lat;
    }
  }
  return [
    [west, south],
    [east, north],
  ];
}

/**
 * Parse and validate an imported GeoJSON FeatureCollection of polygons.
 *
 * Returns a county selection only when every feature's `properties.GEOID`
 * matches a loaded CONUS county; otherwise returns all features verbatim as a
 * custom polygon extent.
 */
export function parseExtent(raw: string, counties: County[]): ParsedExtent {
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    throw new Error('The file is not valid JSON.');
  }
  if (!isRecord(data) || data.type !== 'FeatureCollection') {
    throw new Error('Expected a GeoJSON FeatureCollection.');
  }
  validateCrs(data.crs);
  if (!Array.isArray(data.features) || data.features.length === 0) {
    throw new Error('The FeatureCollection has no features.');
  }

  const features = data.features.map(validatePolygonFeature);
  const conusByGeoid = new Map(counties.map((county) => [county.properties.GEOID, county]));

  const geoids = new Set<string>();
  let allMatchConus = true;
  for (const feature of features) {
    const geoid = isRecord(feature.properties) ? feature.properties.GEOID : undefined;
    if (typeof geoid === 'string' && conusByGeoid.has(geoid)) {
      geoids.add(geoid);
    } else {
      allMatchConus = false;
      break;
    }
  }

  if (allMatchConus) {
    const matched = [...geoids].map((geoid) => conusByGeoid.get(geoid)!);
    return { kind: 'counties', geoids, bounds: extentBounds(matched) };
  }
  return { kind: 'custom', features, bounds: extentBounds(features) };
}

/** Build a FeatureCollection combining selected counties and any custom polygons. */
export function combineExtent(
  counties: County[],
  selected: ReadonlySet<string>,
  customFeatures: PolygonFeature[],
): FeatureCollection<Polygon | MultiPolygon> {
  const selectedFeatures: Feature<Polygon | MultiPolygon, CountyProperties>[] = counties.filter(
    (county) => selected.has(county.properties.GEOID),
  );
  return {
    type: 'FeatureCollection',
    features: [...selectedFeatures, ...customFeatures],
  };
}

/** Format the status bar label for the current selection. */
export function formatSelectionSummary(countyCount: number, customCount: number): string {
  const countyLabel = `${countyCount} ${countyCount === 1 ? 'county' : 'counties'}`;
  const customLabel = `${customCount} custom ${customCount === 1 ? 'polygon' : 'polygons'}`;
  if (customCount === 0) return `${countyLabel} selected`;
  if (countyCount === 0) return customLabel;
  return `${countyLabel} + ${customLabel}`;
}
