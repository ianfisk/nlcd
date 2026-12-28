import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { isInConus, toExtent, type County } from './counties';
import {
  combineExtent,
  extentBounds,
  formatSelectionSummary,
  parseExtent,
  type PolygonFeature,
} from './extent';

const allCounties: County[] = JSON.parse(
  readFileSync(new URL('../../../data/cb_2017_us_county_20m.geojson', import.meta.url), 'utf8'),
).features;
const counties = allCounties.filter(isInConus);

const LARIMER_GEOID = '08069';
const WELD_GEOID = '08123';

const CUSTOM_SQUARE: PolygonFeature = {
  type: 'Feature',
  properties: {},
  geometry: {
    type: 'Polygon',
    coordinates: [
      [
        [-105.5, 40.0],
        [-105.0, 40.0],
        [-105.0, 40.5],
        [-105.5, 40.5],
        [-105.5, 40.0],
      ],
    ],
  },
};

const CUSTOM_MULTI: PolygonFeature = {
  type: 'Feature',
  properties: { name: 'Two parts' },
  geometry: {
    type: 'MultiPolygon',
    coordinates: [
      [
        [
          [-106.0, 39.0],
          [-105.8, 39.0],
          [-105.8, 39.2],
          [-106.0, 39.2],
          [-106.0, 39.0],
        ],
      ],
      [
        [
          [-104.2, 41.0],
          [-104.0, 41.0],
          [-104.0, 41.2],
          [-104.2, 41.2],
          [-104.2, 41.0],
        ],
      ],
    ],
  },
};

describe('parseExtent', () => {
  it('selects counties when every feature matches a CONUS GEOID', () => {
    const exported = JSON.stringify(toExtent(counties, new Set([LARIMER_GEOID, WELD_GEOID])));

    const parsed = parseExtent(exported, counties);

    expect(parsed.kind).toBe('counties');
    if (parsed.kind === 'counties') {
      expect(parsed.geoids).toEqual(new Set([LARIMER_GEOID, WELD_GEOID]));
      expect(parsed.bounds[0][0]).toBeLessThan(parsed.bounds[1][0]);
      expect(parsed.bounds[0][1]).toBeLessThan(parsed.bounds[1][1]);
    }
  });

  it('loads arbitrary polygon FeatureCollections as custom features', () => {
    const raw = JSON.stringify({ type: 'FeatureCollection', features: [CUSTOM_SQUARE, CUSTOM_MULTI] });

    const parsed = parseExtent(raw, counties);

    expect(parsed.kind).toBe('custom');
    if (parsed.kind === 'custom') {
      expect(parsed.features).toHaveLength(2);
      expect(parsed.bounds).toEqual([
        [-106.0, 39.0],
        [-104.0, 41.2],
      ]);
    }
  });

  it('loads mixed county and custom features as a custom extent', () => {
    const larimer = toExtent(counties, new Set([LARIMER_GEOID])).features[0];
    const raw = JSON.stringify({ type: 'FeatureCollection', features: [larimer, CUSTOM_SQUARE] });

    const parsed = parseExtent(raw, counties);

    expect(parsed.kind).toBe('custom');
    if (parsed.kind === 'custom') {
      expect(parsed.features).toHaveLength(2);
    }
  });

  it('accepts a valid WGS84/CRS84 crs member', () => {
    const raw = JSON.stringify({
      type: 'FeatureCollection',
      crs: { type: 'name', properties: { name: 'urn:ogc:def:crs:OGC:1.3:CRS84' } },
      features: [CUSTOM_SQUARE],
    });

    const parsed = parseExtent(raw, counties);

    expect(parsed.kind).toBe('custom');
  });

  it('rejects non-CONUS county GEOIDs (e.g. Alaska) outside CONUS bounds', () => {
    const alaskaCounty = allCounties.find((county) => county.properties.STATEFP === '02')!;
    const raw = JSON.stringify({ type: 'FeatureCollection', features: [alaskaCounty] });

    expect(() => parseExtent(raw, counties)).toThrow(/CONUS bounds/);
  });

  it('rejects custom polygons extending outside CONUS bounds', () => {
    const hawaiiBox: PolygonFeature = {
      type: 'Feature',
      properties: {},
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [-156.0, 19.0],
            [-155.0, 19.0],
            [-155.0, 20.0],
            [-156.0, 20.0],
            [-156.0, 19.0],
          ],
        ],
      },
    };
    const raw = JSON.stringify({ type: 'FeatureCollection', features: [hawaiiBox] });

    expect(() => parseExtent(raw, counties)).toThrow(/CONUS bounds/);
  });

  it('accepts all CONUS counties within the bounds', () => {
    const exported = JSON.stringify({ type: 'FeatureCollection', features: counties });

    const parsed = parseExtent(exported, counties);

    expect(parsed.kind).toBe('counties');
    if (parsed.kind === 'counties') {
      expect(parsed.geoids.size).toBe(counties.length);
    }
  });

  it.each([
    ['not json', '{bad'],
    ['not a FeatureCollection', JSON.stringify(CUSTOM_SQUARE)],
    ['empty features', JSON.stringify({ type: 'FeatureCollection', features: [] })],
    [
      'non-polygon feature',
      JSON.stringify({
        type: 'FeatureCollection',
        features: [{ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: [-105, 40] } }],
      }),
    ],
    [
      'missing geometry',
      JSON.stringify({
        type: 'FeatureCollection',
        features: [{ type: 'Feature', properties: {}, geometry: null }],
      }),
    ],
    [
      'too few ring positions',
      JSON.stringify({
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            properties: {},
            geometry: { type: 'Polygon', coordinates: [[[-105, 40], [-104, 40], [-105, 40]]] },
          },
        ],
      }),
    ],
    [
      'out-of-range longitude',
      JSON.stringify({
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            properties: {},
            geometry: {
              type: 'Polygon',
              coordinates: [[[-500000, 40], [-499900, 40], [-499900, 41], [-500000, 40]]],
            },
          },
        ],
      }),
    ],
    [
      'out-of-range latitude',
      JSON.stringify({
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            properties: {},
            geometry: {
              type: 'Polygon',
              coordinates: [[[-105, 55], [-104, 55], [-104, 56], [-105, 55]]],
            },
          },
        ],
      }),
    ],
    [
      'non-WGS84 crs',
      JSON.stringify({
        type: 'FeatureCollection',
        crs: { type: 'name', properties: { name: 'EPSG:5070' } },
        features: [CUSTOM_SQUARE],
      }),
    ],
  ])('rejects %s', (_label, raw) => {
    expect(() => parseExtent(raw, counties)).toThrow();
  });
});

describe('extentBounds', () => {
  it('computes bounds across Polygon and MultiPolygon features', () => {
    expect(extentBounds([CUSTOM_SQUARE, CUSTOM_MULTI])).toEqual([
      [-106.0, 39.0],
      [-104.0, 41.2],
    ]);
  });
});

describe('combineExtent', () => {
  it('combines selected counties and custom features into one FeatureCollection', () => {
    const combined = combineExtent(counties, new Set([LARIMER_GEOID]), [CUSTOM_SQUARE]);

    expect(combined.type).toBe('FeatureCollection');
    expect(combined.features).toHaveLength(2);
    expect(combined.features[0].properties?.GEOID).toBe(LARIMER_GEOID);
    expect(combined.features[1]).toBe(CUSTOM_SQUARE);
  });
});

describe('formatSelectionSummary', () => {
  it('formats county-only, custom-only, and combined counts', () => {
    expect(formatSelectionSummary(0, 0)).toBe('0 counties selected');
    expect(formatSelectionSummary(1, 0)).toBe('1 county selected');
    expect(formatSelectionSummary(3, 0)).toBe('3 counties selected');
    expect(formatSelectionSummary(0, 1)).toBe('1 custom polygon');
    expect(formatSelectionSummary(0, 2)).toBe('2 custom polygons');
    expect(formatSelectionSummary(1, 1)).toBe('1 county + 1 custom polygon');
    expect(formatSelectionSummary(2, 3)).toBe('2 counties + 3 custom polygons');
  });
});
