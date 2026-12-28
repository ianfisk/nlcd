<script lang="ts">
  import { Deck, MapView, WebMercatorViewport, type Color } from '@deck.gl/core';
  import { FillStyleExtension } from '@deck.gl/extensions';
  import { GeoJsonLayer } from '@deck.gl/layers';
  import type { Position } from 'geojson';
  import { onMount } from 'svelte';
  import {
    countiesAlong,
    countyName,
    indexCounties,
    type County,
    type CountyProperties,
  } from './counties';
  import type { LonLatBounds, PolygonFeature } from './extent';

  export interface FitRequest {
    bounds: LonLatBounds;
    id: number;
  }

  interface Props {
    counties: County[];
    selected: ReadonlySet<string>;
    customFeatures: PolygonFeature[];
    fitRequest?: FitRequest;
    ontoggle: (geoid: string) => void;
    onpaint: (geoids: string[]) => void;
    onimport: (file: File) => void;
  }
  let {
    counties,
    selected,
    customFeatures,
    fitRequest,
    ontoggle,
    onpaint,
    onimport,
  }: Props = $props();

  // Same palette as app.css, plus a teal dotted fill for custom extents.
  const WHITE: Color = [255, 255, 255];
  const LINE: Color = [203, 213, 225];
  const ACCENT: Color = [59, 130, 246];
  const HIGHLIGHT: Color = [254, 240, 138];
  const HOVER: Color = [59, 130, 246, 40];
  const CUSTOM_DOT: Color = [13, 148, 136];
  const CUSTOM_BG: Color = [13, 148, 136, 20];

  const CUSTOM_FILL_EXTENSION = new FillStyleExtension({ pattern: true, proceduralPattern: true });
  const CUSTOM_PATTERN_MAPPING = {
    dots: { type: 'dots' as const, radius: 1.5, gap: 6, angle: 0, skew: 0 },
  };
  const getDotPattern = () => 'dots';

  const CONUS_BOUNDS: LonLatBounds = [
    [-124.8, 24.4],
    [-66.9, 49.4],
  ];
  const MIN_ZOOM = 2;
  const MAX_ZOOM = 12;

  let container: HTMLDivElement;
  let deck = $state.raw<Deck<MapView>>();
  let hovered = $state.raw<County>();
  let shiftHeld = false;
  let dragDepth = 0;
  let draggingFile = $state(false);

  /** Where the current paint stroke last was, or null when not painting. */
  let brush: Position | null = null;
  let painting = false;

  const index = $derived(indexCounties(counties));
  const selectedCounties = $derived(
    counties.filter((county) => selected.has(county.properties.GEOID)),
  );

  onMount(() => {
    const { clientWidth: width, clientHeight: height } = container;
    const { longitude, latitude, zoom } = new WebMercatorViewport({ width, height }).fitBounds(
      CONUS_BOUNDS,
      { padding: 16 },
    );
    const instance = new Deck({
      parent: container,
      // deck.gl 10 prefers WebGPU, where 1 px outlines break up.
      deviceProps: { type: 'webgl' },
      views: new MapView({ id: 'map' }),
      initialViewState: { longitude, latitude, zoom, minZoom: MIN_ZOOM, maxZoom: MAX_ZOOM },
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
      getTooltip: () => (hovered && !shiftHeld ? { text: countyName(hovered) } : null),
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
          id: 'counties',
          data: counties,
          getFillColor: WHITE,
          getLineColor: LINE,
          lineWidthUnits: 'pixels',
          getLineWidth: 1,
        }),
        // Drawn on top so that a selected county's outline is not covered by
        // its neighbors.
        new GeoJsonLayer<CountyProperties>({
          id: 'selected',
          data: selectedCounties,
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
        new GeoJsonLayer({
          id: 'custom',
          data: customFeatures,
          getFillColor: CUSTOM_DOT,
          getFillPatternBackgroundColor: CUSTOM_BG,
          getLineColor: CUSTOM_DOT,
          lineWidthUnits: 'pixels',
          getLineWidth: 1.5,
          fillPatternMapping: CUSTOM_PATTERN_MAPPING,
          fillPatternSizeUnits: 'pixels',
          getFillPattern: getDotPattern,
          extensions: [CUSTOM_FILL_EXTENSION],
        }),
      ],
    });
  });

  $effect(() => {
    if (!deck || !fitRequest) return;
    const { clientWidth: width, clientHeight: height } = container;
    if (!width || !height) return;
    const [[west, south], [east, north]] = fitRequest.bounds;
    const eps = 0.01;
    const bounds: LonLatBounds = [
      [west === east ? west - eps : west, south === north ? south - eps : south],
      [west === east ? east + eps : east, south === north ? north + eps : north],
    ];
    const fitted = new WebMercatorViewport({ width, height }).fitBounds(bounds, {
      padding: 32,
      maxZoom: MAX_ZOOM,
    });
    deck.setProps({
      initialViewState: {
        longitude: fitted.longitude,
        latitude: fitted.latitude,
        zoom: fitted.zoom,
        minZoom: MIN_ZOOM,
        maxZoom: MAX_ZOOM,
        transitionDuration: 300,
      },
    });
  });

  function hasFiles(event: DragEvent): boolean {
    return !!event.dataTransfer?.types.includes('Files');
  }

  function handleDragEnter(event: DragEvent) {
    if (!hasFiles(event)) return;
    event.preventDefault();
    dragDepth += 1;
    draggingFile = true;
  }

  function handleDragOver(event: DragEvent) {
    if (!hasFiles(event)) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
  }

  function handleDragLeave(event: DragEvent) {
    if (!hasFiles(event)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) draggingFile = false;
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault();
    dragDepth = 0;
    draggingFile = false;
    const file = event.dataTransfer?.files[0];
    if (file) onimport(file);
  }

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

<div
  class="map"
  bind:this={container}
  role="application"
  aria-label="Map of US counties"
  ondragenter={handleDragEnter}
  ondragover={handleDragOver}
  ondragleave={handleDragLeave}
  ondrop={handleDrop}
>
  {#if draggingFile}
    <div class="drop-overlay" aria-hidden="true">Drop GeoJSON to load extent</div>
  {/if}
</div>
