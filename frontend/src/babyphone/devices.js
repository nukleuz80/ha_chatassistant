import { caSoundNames } from './detection.js';
import { caNightSettings } from './night-settings.js';

// The last start from this device and account. Anything unexpected means no quick start.
export function caBabyStartKey(card) {
  return `chatassistant_babyphone_${card._stationId}_start_${card._hass?.user?.id}`;
}

export function caBabyStart(card) {
  let raw;
  try { raw = JSON.parse(localStorage.getItem(caBabyStartKey(card))); } catch { return null; }
  const inside = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
  const ids = value => Array.isArray(value) && value.every(id => typeof id === 'string');
  const valid = raw && ids(raw.targets) && ids(raw.detect) && raw.detect.length &&
    raw.detect.every(id => Object.hasOwn(caSoundNames, id)) &&
    raw.profiles && Object.values(raw.profiles).every(p => p && (!p.targets || ids(p.targets))) &&
    (!raw.detect.includes('custom') || raw.profiles.custom?.classes?.length) && ids(raw.priority) &&
    ['low', 'medium', 'high'].includes(raw.cry_sensitivity) && inside(raw.sensitivity, 1, 100) &&
    (raw.cry_prefilter === 'auto' || inside(raw.cry_prefilter, 1, 100)) &&
    inside(raw.duration, 1, 30) && inside(raw.cooldown, 5, 3600);
  return valid ? raw : null;
}

export function caBabyBatterySensor(card) {
  try {
    return caNightSettings(JSON.parse(localStorage.getItem(`chatassistant_babyphone_${card._stationId}_night`))).batterySensor;
  } catch { return ''; }
}

export function caBabyReceivers(start) {
  return new Set(start.detect.flatMap(id => start.profiles[id]?.targets ?? start.targets));
}

// Safari has no battery API. Only the open iOS app keeps its own sensors current,
// and nothing links this browser to one of them, so the user has to pick it.
export function caAppBatteries(hass) {
  if (globalThis.navigator?.getBattery || !window.webkit?.messageHandlers?.externalBus) return [];
  return Object.keys(hass?.states || {}).filter(id => id.startsWith('sensor.') &&
    hass.entities?.[id]?.platform === 'mobile_app' &&
    hass.states[id].attributes?.device_class === 'battery').sort();
}

export async function caBattery(hass, sensor) {
  if (globalThis.navigator?.getBattery) {
    try {
      const { level, charging } = await navigator.getBattery();
      return { level: Math.round(level * 100), charging };
    } catch { return null; }
  }
  if (!sensor || !caAppBatteries(hass).includes(sensor)) return null;
  const value = hass.states[sensor].state;
  const level = /^\d+(\.\d+)?$/.test(value) ? Math.round(Number(value)) : -1;
  if (level < 0 || level > 100) return null;
  const state = hass.states[sensor.replace(/_level(_\d+)?$/, '_state$1')]?.state;
  return { level, charging: { Charging: true, Full: true, 'Not Charging': false }[state] ?? null };
}

