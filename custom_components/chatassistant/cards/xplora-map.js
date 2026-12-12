/** Render the Xplora day track using Home Assistant's map component. */

async function ensureMap() {
  if (customElements.get('ha-map')) return true;
  if (!globalThis.loadCardHelpers) return false;
  const load = async () => {
    const helpers = await globalThis.loadCardHelpers();
    helpers.createCardElement({ type: 'map', entities: [] });
    await customElements.whenDefined('ha-map');
    return true;
  };
  let timer;
  try {
    return await Promise.race([
      load(),
      new Promise((resolve) => { timer = setTimeout(() => resolve(false), 3500); }),
    ]);
  } catch {
    return !!customElements.get('ha-map');
  } finally {
    clearTimeout(timer);
  }
}

function locationMarker(label, pulse) {
  const marker = document.createElement('span');
  marker.setAttribute('role', 'img');
  marker.setAttribute('aria-label', label);
  marker.title = label;
  const shadow = marker.attachShadow({ mode: 'open' });
  shadow.innerHTML = `
    <style>
      :host { display: grid; place-items: center; inline-size: 32px; block-size: 32px; }
      i, b { grid-area: 1 / 1; border-radius: 50%; background: #1264cf; }
      i { inline-size: 24px; block-size: 24px; opacity: .35; }
      b { inline-size: 12px; block-size: 12px; border: 2px solid white; box-shadow: 0 1px 5px #18283d80; }
      :host([data-current]) i { animation: xplora-pulse 2.2s ease-out infinite; }
      @keyframes xplora-pulse {
        from { transform: scale(.65); opacity: .6; }
        to { transform: scale(1.7); opacity: 0; }
      }
      @media (prefers-reduced-motion: reduce) { i { animation: none !important; } }
    </style>
    <i aria-hidden="true"></i><b aria-hidden="true"></b>`;
  marker.toggleAttribute('data-current', pulse);
  return marker;
}

function routeBounds(points, reference) {
  const latitudes = points.map((point) => point.lat);
  const longitudes = points.map((point) =>
    reference.lng + ((point.lng - reference.lng + 540) % 360) - 180,
  );
  // The native map fits locations but does not fit its path overlays.
  return [
    [Math.min(...latitudes), Math.min(...longitudes)],
    [Math.max(...latitudes), Math.max(...longitudes)],
  ].map((location, index) => {
    const element = document.createElement('span');
    element.setAttribute('aria-hidden', 'true');
    element.style.visibility = 'hidden';
    return { id: `xplora-route-bound-${index}`, location, element, elementSize: [1, 1] };
  });
}

export async function buildMovementMap({ points, fix, day, today }, hass, name, label) {
  if (!await ensureMap()) return null;
  const map = document.createElement('ha-map');
  map.hass = hass;
  map.autoFit = true;
  map.zoom = 16;
  map.themeMode = 'auto';
  map.fitPadding = { top: 24, bottom: 24, left: 24, right: 24 };
  const current = day === today;
  const endpoint = current ? fix : points.at(-1);
  map.paths = points.length > 1 ? [{
    name,
    color: '#1985de',
    points: points.map((point) => ({
      point: [point.lat, point.lng], timestamp: new Date(point.tm),
    })),
  }] : [];
  if (endpoint) {
    map.editableLocations = [{
      id: 'xplora-last-fix',
      location: [endpoint.lat, endpoint.lng],
      element: locationMarker(label, current), elementSize: [32, 32], title: label,
    }, ...(points.length ? routeBounds(points, endpoint) : [])];
  }
  map.setAttribute('aria-label', name);
  return map;
}
