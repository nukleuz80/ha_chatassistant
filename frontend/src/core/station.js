import { safeGetStorage, safeSetStorage } from './storage.js';
import { CA_GLOBAL_DOORBELL_KEY, CA_GLOBAL_REACHABILITY_KEY } from '../header.js';

export function caExistingStationId() {
  return safeGetStorage('chatassistant_station_id', '');
}

// Home Assistant knows this device by its login under another id, for example
// because the app uses separate storage at home and away. Take that id over.
const CA_ADOPTED_KEY = 'chatassistant_adopted';

export function caCanAdopt(stationId) {
  try {
    return caExistingStationId() === stationId && !window.sessionStorage.getItem(CA_ADOPTED_KEY);
  } catch (_err) {
    return false; // without storage the id could not be kept anyway
  }
}

export function caAdoptStation(oldId, newId) {
  try {
    const { localStorage, sessionStorage } = window;
    sessionStorage.setItem(CA_ADOPTED_KEY, newId); // reload at most once per tab
    for (const key of Object.keys(localStorage).filter(k => k.includes(oldId))) {
      const target = key.replace(oldId, newId);
      if (localStorage.getItem(target) === null) localStorage.setItem(target, localStorage.getItem(key));
      localStorage.removeItem(key);
    }
    localStorage.setItem('chatassistant_station_id', newId);
    if (caExistingStationId() === newId) window.location.reload();
  } catch (_err) { /* keep the current id */ }
}

export function caGlobalReachability(stationId = caExistingStationId()) {
  // Migrate the former setting „Türklingel auf allen HA-Seiten“ for this device.
  const doorbell = Boolean(stationId && safeGetStorage(`${CA_GLOBAL_DOORBELL_KEY}${stationId}`, '') === '1');
  const defaults = { enabled: doorbell, doorbell, call: true, phone: true, conference: true, messages: false };
  const saved = safeGetStorage(CA_GLOBAL_REACHABILITY_KEY, '');
  if (!saved) {
    if (doorbell) safeSetStorage(CA_GLOBAL_REACHABILITY_KEY, JSON.stringify(defaults));
    return defaults;
  }
  try {
    return { ...defaults, ...JSON.parse(saved) };
  } catch (_err) {
    return defaults;
  }
}

export const CA_SIDEBAR_UNREAD_KEY = 'chatassistant_sidebar_unread';
export const CA_SIDEBAR_PATH_KEY = 'chatassistant_sidebar_path';
export const CA_CHAT_UNREAD_KEY = 'chatassistant_chat_unread';

