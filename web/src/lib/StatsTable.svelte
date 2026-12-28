<script lang="ts">
  import type { ClassStats } from './api';

  let { stats }: { stats: ClassStats[] } = $props();

  const km2 = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const total = $derived(stats.reduce((sum, row) => sum + row.total_km2, 0));
</script>

<div class="tscroll">
  <table>
    <thead>
      <tr>
        <th>Code</th>
        <th>Land cover</th>
        <th class="num">Area (km²)</th>
        <th class="num">Share</th>
      </tr>
    </thead>
    <tbody>
      {#each stats as row (row.code)}
        <tr>
          <td>{row.code}</td>
          <td>{row.label}</td>
          <td class="num">{km2.format(row.total_km2)}</td>
          <td class="num">
            {row.percentage.toFixed(2)}%<span class="bar-mini"
              ><i style:width="{row.percentage}%"></i></span
            >
          </td>
        </tr>
      {/each}
    </tbody>
    <tfoot>
      <tr>
        <td></td>
        <td>Total</td>
        <td class="num">{km2.format(total)}</td>
        <td></td>
      </tr>
    </tfoot>
  </table>
</div>
