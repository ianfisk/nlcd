<script lang="ts">
  import { onMount } from 'svelte';
  import { DATASETS, fetchStats, hasApi, type ClassStats, type Dataset } from './lib/api';
  import { loadCounties, toExtent, type County } from './lib/counties';
  import CountyMap from './lib/CountyMap.svelte';
  import StatsTable from './lib/StatsTable.svelte';

  const EXPORT_NAME = 'query_extent.geojson';

  let counties = $state.raw<County[]>([]);
  let selected = $state.raw<ReadonlySet<string>>(new Set());
  let dataset = $state<Dataset>('nlcd');
  let apiAvailable = $state<boolean>();
  let stats = $state.raw<ClassStats[]>();
  let request = $state.raw<AbortController>();
  let error = $state('');

  onMount(async () => {
    hasApi().then((available) => (apiAvailable = available));
    try {
      counties = await loadCounties();
    } catch (cause) {
      error = `Could not load the counties. ${(cause as Error).message}`;
    }
  });

  function select(next: ReadonlySet<string>) {
    selected = next;
    clearStats();
  }

  /** Drop results, and any still on their way, that no longer describe the query. */
  function clearStats() {
    request?.abort();
    request = undefined;
    stats = undefined;
    error = '';
  }

  function toggle(geoid: string) {
    const next = new Set(selected);
    if (!next.delete(geoid)) next.add(geoid);
    select(next);
  }

  function paint(geoids: string[]) {
    if (geoids.some((geoid) => !selected.has(geoid))) select(new Set([...selected, ...geoids]));
  }

  async function getStats() {
    const mine = new AbortController();
    request = mine;
    stats = undefined;
    error = '';
    try {
      stats = await fetchStats(dataset, toExtent(counties, selected), mine.signal);
    } catch (cause) {
      if (!mine.signal.aborted) error = `Could not get stats. ${(cause as Error).message}`;
    } finally {
      if (request === mine) request = undefined;
    }
  }

  function exportExtent() {
    const json = JSON.stringify(toExtent(counties, selected));
    const url = URL.createObjectURL(new Blob([json], { type: 'application/geo+json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = EXPORT_NAME;
    link.click();
    // Revoking right away can cancel the download before it has read the data.
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  }
</script>

<main>
  <h1><span class="accent">NLCD</span> query builder</h1>
  <p class="sub">
    Select counties to define an area, then
    {apiAvailable ? 'see' : 'export it to find out'} how much of each
    <a href="https://www.mrlc.gov/data" target="_blank" rel="noopener noreferrer"
      >NLCD 2025 land-cover class</a
    >
    it contains, or how much of it is
    <a href="https://zenodo.org/records/5548555" target="_blank" rel="noopener noreferrer"
      >irrigated (LANID 2017)</a
    >.
  </p>

  <ul class="gestures" aria-label="Map controls">
    <li><kbd>Shift</kbd> + <kbd>drag</kbd> paint across counties to select them</li>
    <li><kbd>click</kbd> add or remove one county</li>
    <li><kbd>drag</kbd> pan</li>
    <li><kbd>scroll</kbd> zoom</li>
  </ul>

  <CountyMap {counties} {selected} ontoggle={toggle} onpaint={paint} />

  <div class="bar">
    <span class="count" role="status">
      {selected.size}
      {selected.size === 1 ? 'county' : 'counties'} selected
    </span>
    <button type="button" disabled={!selected.size} onclick={() => select(new Set())}>Clear</button>
    <button
      type="button"
      class={{ primary: apiAvailable === false }}
      disabled={!selected.size}
      onclick={exportExtent}>Export GeoJSON</button
    >
    {#if apiAvailable}
      <select aria-label="Dataset" bind:value={dataset} onchange={clearStats}>
        {#each Object.entries(DATASETS) as [name, label] (name)}
          <option value={name}>{label}</option>
        {/each}
      </select>
      <button
        type="button"
        class="primary"
        disabled={!selected.size || !!request}
        onclick={getStats}>{request ? 'Calculating…' : 'Get stats'}</button
      >
    {/if}
  </div>

  {#if error}
    <p class="status error" role="alert">{error}</p>
  {/if}

  {#if apiAvailable === false}
    <p class="note">
      To get the stats, run <code>nlcd-stats {EXPORT_NAME}</code> on the exported file. For
      irrigation, add <code>--dataset lanid</code>.
    </p>
  {/if}

  {#if stats}
    <StatsTable {stats} />
  {/if}
</main>
