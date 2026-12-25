import { caSetLang, caT } from '../core/i18n.js';
import { caSidebarUnread } from '../core/sidebar-unread.js';
import { caExistingStationId, caGlobalReachability } from '../core/station.js';
import { safeSetStorage } from '../core/storage.js';
import { CA_GLOBAL_REACHABILITY_KEY } from '../header.js';
import { caGlobalFrontendHass } from './frontend-hass.js';
import { caGetRuntime } from './runtime.js';
import { caStationIdentity } from './state.js';
import { caDialog } from '../ui/dialogs.js';

const caGlobalSettingsRequests = new WeakMap();

function caReadGlobalSettings(hass) {
  const connection = hass.connection;
  const pending = caGlobalSettingsRequests.get(connection);
  if (pending) return pending;
  const request = hass.callWS({ type: 'chatassistant/privacy/overview', reachability_only: true })
    .catch((err) => err?.code === 'unknown_command' ? {} : null)
    .finally(() => caGlobalSettingsRequests.delete(connection));
  caGlobalSettingsRequests.set(connection, request);
  return request;
}

// A passive registration belongs to the HA socket. It never boots signaling,
// subscribes to calls or opens media. HA renews the subscription on reconnect.
const caPassiveTabs = new WeakMap();

function caPassiveIdentity() {
  // Re-read storage inside the lock when two new tabs start together.
  if (caExistingStationId()) return caStationIdentity();
  const state = window.__caRuntime?.state || caStationIdentity();
  safeSetStorage('chatassistant_station_id', state._stationId);
  safeSetStorage('chatassistant_station_name', state._stationName);
  safeSetStorage('chatassistant_station_name_auto', state._stationNameAuto ? '1' : '');
  return caExistingStationId() ? caStationIdentity() : null;
}

async function caRegisterPassive(hass) {
  const { connection } = hass;
  const state = typeof navigator !== 'undefined' && navigator.locks?.request
    ? await navigator.locks.request('chatassistant_station_id', caPassiveIdentity)
    : caPassiveIdentity();
  if (!state) return;
  const previous = caPassiveTabs.get(connection);
  const id = state._stationId;
  const name = state._stationName;
  if (previous?.id === id && previous.name === name) return;
  const subscription = connection.subscribeMessage(() => {}, {
    type: 'chatassistant/register',
    station_id: id,
    name,
    passive: true,
  });
  caPassiveTabs.set(connection, { id, name, subscription });
  try {
    await subscription;
  } catch (err) {
    if (caPassiveTabs.get(connection)?.subscription === subscription) {
      caPassiveTabs.delete(connection);
    }
    throw err;
  }
  if (previous) await (await previous.subscription)();
}

// The global bootstrap was originally introduced for the doorbell.
export async function caStartGlobalDoorbellRuntime(hass = caGlobalFrontendHass()) {
  if (!hass?.connection || !hass.user) return false;
  const settings = await caReadGlobalSettings(hass);
  if (!settings) return null;
  const allowed = settings.global_reachability !== false;
  window.__caRuntime?.setGlobalAllowed(allowed);
  const stationId = caExistingStationId();
  if (!allowed || caGlobalReachability(stationId).enabled !== true) {
    if (settings.auto_register === true) {
      caSetLang(hass);
      try {
        await caRegisterPassive(hass);
      } catch (_err) {
        return null;
      }
    }
    return false;
  }
  caSetLang(hass);
  const runtime = caGetRuntime();
  if (!runtime) return false;
  runtime.globalAllowed = true;
  if (!stationId) {
    const state = runtime.state;
    safeSetStorage('chatassistant_station_id', state._stationId);
    safeSetStorage('chatassistant_station_name', state._stationName);
    safeSetStorage('chatassistant_station_name_auto', state._stationNameAuto ? '1' : '');
  }
  if (!runtime.state._originConfig) {
    runtime.state._originConfig = {
      title: 'ChatAssistant',
      layout: 'detail',
      _globalRuntime: true,
    };
  }
  runtime.boot(hass);
  runtime.updateStationTabs();
  return runtime.booted;
}

// The same device opt-in can be reached from a HA page without the dashboard card.
async function caPromptGlobalReachability(hass) {
  const settings = await caReadGlobalSettings(hass);
  if (!settings || settings.global_reachability === false) return;
  caSetLang(hass);
  const runtime = caGetRuntime();
  runtime._ensureDock();
  const prefs = caGlobalReachability();
  const root = runtime.dock.shadowRoot;
  const choice = caDialog(root, {
    title: caT('Auf allen HA-Seiten'),
    message: prefs.enabled
      ? caT('Auf diesem Gerät klingelt ChatAssistant auf allen HA-Seiten.')
      : caT('Sollen Anrufe, Festnetz (falls eingerichtet) und Konferenzeinladungen auch auf HA-Seiten ohne ChatAssistant-Karte klingeln? Das gilt nur für dieses Gerät.'),
    confirmText: prefs.enabled ? caT('Ausschalten') : caT('Auf diesem Gerät einschalten'),
    focusCancel: true,
  });
  [...root.querySelectorAll('.ca-dialog')].at(-1)?.classList.add('ca-reachability-dialog');
  if (!await choice) return;
  prefs.enabled = !prefs.enabled;
  safeSetStorage(CA_GLOBAL_REACHABILITY_KEY, JSON.stringify(prefs));
  if (prefs.enabled) void caStartGlobalDoorbellRuntime(hass);
  else runtime.updateStationTabs();
}

function caScheduleGlobalDoorbellRuntime(attempt = 0) {
  if (typeof document === 'undefined' || typeof window === 'undefined') return;
  const search = window.location?.search;
  const setup = search && new URLSearchParams(search).get('ca_tab') === 'reachability';
  const retry = () => {
    if (attempt >= 120 || !window.setTimeout) return;
    window.clearTimeout(window.__caGlobalDoorbellTimer);
    window.__caGlobalDoorbellTimer = window.setTimeout(
      () => caScheduleGlobalDoorbellRuntime(attempt + 1),
      1000
    );
  };
  const hass = caGlobalFrontendHass();
  if (hass?.connection && hass.user) {
    caSidebarUnread.start(hass);
    void caStartGlobalDoorbellRuntime(hass).then((started) => {
      if (started === null) retry();
    });
    if (setup) void caPromptGlobalReachability(hass);
    return;
  }
  retry();
}

caScheduleGlobalDoorbellRuntime();
if (typeof window !== 'undefined') {
  window.addEventListener?.('storage', (ev) => {
    // Follow the winning ID on origins without Web Locks and renames in other tabs.
    if ((ev.key === 'chatassistant_station_id' && ev.newValue) || ev.key === 'chatassistant_station_name') {
      const hass = caGlobalFrontendHass();
      if (caPassiveTabs.has(hass?.connection)) void caStartGlobalDoorbellRuntime(hass);
    }
    if (ev.key === CA_GLOBAL_REACHABILITY_KEY && caGlobalReachability().enabled === true) {
      void caStartGlobalDoorbellRuntime();
    }
  });
  window.addEventListener?.('focus', () => {
    const hass = caGlobalFrontendHass();
    const passive = caPassiveTabs.get(hass?.connection);
    if (window.__caRuntime?.booted || caGlobalReachability().enabled === true ||
        (passive && passive.name !== caStationIdentity()._stationName)) {
      void caStartGlobalDoorbellRuntime(hass);
    }
  });
  window.addEventListener?.('location-changed', () => {
    caSidebarUnread.render();
    if (!window.__caRuntime?.booted && caGlobalReachability().enabled === true) {
      void caStartGlobalDoorbellRuntime();
    }
  });
}

