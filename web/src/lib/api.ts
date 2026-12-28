import type { FeatureCollection } from 'geojson';

export interface ClassStats {
  code: number;
  label: string;
  total_km2: number;
  percentage: number;
}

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
  extent: FeatureCollection,
  signal: AbortSignal,
): Promise<ClassStats[]> {
  const response = await fetch('api/stats', {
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
