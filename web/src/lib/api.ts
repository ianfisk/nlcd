import type { FeatureCollection } from 'geojson';

export interface ClassStats {
  code: number;
  label: string;
  total_km2: number;
  percentage: number;
}

/** The datasets `nlcd-server` can query, by the name its API knows them by. */
export const DATASETS = {
  nlcd: 'Land cover (NLCD 2025)',
  lanid: 'Irrigation (LANID 2020)',
};
export type Dataset = keyof typeof DATASETS;

/** True when the page is served by the local `nlcd-server`, false on a static host. */
export async function hasApi(): Promise<boolean> {
  try {
    const response = await fetch('api/health');
    return response.ok && (await response.json()).status === 'ok';
  } catch {
    return false; // unreachable, or an HTML page instead of JSON
  }
}

export async function fetchStats(
  dataset: Dataset,
  extent: FeatureCollection,
  signal: AbortSignal,
): Promise<ClassStats[]> {
  const response = await fetch(`api/stats?dataset=${dataset}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(extent),
    signal,
  });
  if (!response.ok) {
    const detail = await response.json().then(
      (body) => body.detail,
      () => null,
    );
    throw new Error(
      typeof detail === 'string' ? detail : `The server returned ${response.status}.`,
    );
  }
  return response.json();
}
