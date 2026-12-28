<script lang="ts">
  import { Deck, MapView, WebMercatorViewport, type Color } from '@deck.gl/core';
  import { GeoJsonLayer } from '@deck.gl/layers';
  import type { Position } from 'geojson';
  import { onMount } from 'svelte';
  import {
    countiesAlong,
    countyName,
    indexCounties,
    isInNlcd,
    type County,
    type CountyProperties,
  } from './counties';

  interface Props {
    counties: County[];
    selected: ReadonlySet<string>;
    ontoggle: (geoid: string) => void;
    onpaint: (geoids: string[]) => void;
  }
  let { counties, selected, ontoggle, onpaint }: Props = $props();

  // Same palette as app.css.
  const WHITE: Color = [255, 255, 255];
  const LINE: Color = [203, 213, 225];
  const ACCENT: Color = [59, 130, 246];
  const HIGHLIGHT: Color = [254, 240, 138];
  const HOVER: Color = [59, 130, 246, 40];
  const DISABLED: Color = [243, 244, 246];

  const LOWER_48: [[number, number], [number, number]] = [
    [-124.8, 24.4],
    [-66.9, 49.4],
  ];

  let container: HTMLDivElement;
  let deck = $state.raw<Deck<MapView>>();
  let hovered = $state.raw<County>();
  let shiftHeld = false;

  /** Where the current paint stroke last was, or null when not painting. */
  let brush: Position | null = null;
  let painting = false;

  const selectable = $derived(counties.filter(isInNlcd));
  const outside = $derived(counties.filter((county) => !isInNlcd(county)));
  const index = $derived(indexCounties(selectable));

  onMount(() => {
    const { clientWidth: width, clientHeight: height } = container;
    const { longitude, latitude, zoom } = new WebMercatorViewport({ width, height }).fitBounds(
      LOWER_48,
      { padding: 16 },
    );
    const instance = new Deck({
      parent: container,
      // deck.gl 10 prefers WebGPU, where 1 px outlines break up.
      deviceProps: { type: 'webgl' },
      views: new MapView({ id: 'map' }),
      initialViewState: { longitude, latitude, zoom, minZoom: 2, maxZoom: 12 },
      controller: {
        dragRotate: false, // leaves Shift+drag free for painting
        doubleClickZoom: false, // otherwise every click waits 300 ms
        keyboard: { rotateSpeedX: 0, rotateSpeedY: 0 },
      },
      getCursor: ({ isDragging }) => {
        if (painting || shiftHeld) return 'crosshair';
        if (isDragging) return 'grabbing';
        return hovered ? 'pointer' : 'grab';
      },
      getTooltip: () => (hovered ? { text: countyName(hovered) } : null),
      onHover: ({ x, y }) => {
        hovered = countyAt(x, y);
      },
      onClick: (_info, event) => {
        const county = countyAt(event.offsetCenter.x, event.offsetCenter.y);
        if (county) ontoggle(county.properties.GEOID);
      },
      onDragStart: (_info, event) => {
        painting = event.srcEvent.shiftKey;
        if (!painting) return;
        // The drag is only recognized after a few pixels, so start the stroke
        // back where the button went down.
        const { x, y } = event.offsetCenter;
        brush = toLngLat(x - event.deltaX, y - event.deltaY);
        paintTo(x, y);
      },
      onDrag: (_info, event) => {
        if (painting) paintTo(event.offsetCenter.x, event.offsetCenter.y);
      },
      onDragEnd: (_info, event) => {
        if (painting) paintTo(event.offsetCenter.x, event.offsetCenter.y);
        painting = false;
        brush = null;
      },
    });
    deck = instance;
    return () => instance.finalize();
  });

  // No layer is `pickable`. deck.gl would render all counties to a hidden buffer
  // on every pointer event, and without a fast GPU that takes so long that it
  // drops clicks. `countiesAlong` answers the same question from the geometry.
  $effect(() => {
    deck?.setProps({
      layers: [
        new GeoJsonLayer<CountyProperties>({
          id: 'outside-nlcd',
          data: outside,
          getFillColor: DISABLED,
          getLineColor: LINE,
          lineWidthUnits: 'pixels',
          getLineWidth: 0.5,
        }),
        new GeoJsonLayer<CountyProperties>({
          id: 'counties',
          data: selectable,
          getFillColor: WHITE,
          getLineColor: LINE,
          lineWidthUnits: 'pixels',
          getLineWidth: 1,
        }),
        // Drawn on top so that a selected county's outline is not covered by
        // its neighbors.
        new GeoJsonLayer<CountyProperties>({
          id: 'selected',
          data: selectable.filter((county) => selected.has(county.properties.GEOID)),
          getFillColor: HIGHLIGHT,
          getLineColor: ACCENT,
          lineWidthUnits: 'pixels',
          getLineWidth: 1.5,
        }),
        new GeoJsonLayer<CountyProperties>({
          id: 'hovered',
          data: hovered ? [hovered] : [],
          getFillColor: HOVER,
          stroked: false,
        }),
      ],
    });
  });

  /** Canvas pixels to longitude/latitude, or null outside the map. */
  function toLngLat(x: number, y: number): Position | null {
    const viewport = deck?.getViewports()[0];
    if (!viewport || x < 0 || y < 0 || x > viewport.width || y > viewport.height) return null;
    return viewport.unproject([x, y]);
  }

  function countyAt(x: number, y: number): County | undefined {
    const point = toLngLat(x, y);
    return point ? countiesAlong(index, point, point)[0] : undefined;
  }

  function paintTo(x: number, y: number) {
    const point = toLngLat(x, y);
    if (point) {
      const touched = countiesAlong(index, brush ?? point, point);
      onpaint(touched.map((county) => county.properties.GEOID));
    }
    brush = point;
  }
</script>

<svelte:window
  onkeydown={(event) => (shiftHeld = event.shiftKey)}
  onkeyup={(event) => (shiftHeld = event.shiftKey)}
  onblur={() => (shiftHeld = false)}
/>

<div class="map" bind:this={container} role="application" aria-label="Map of US counties"></div>
