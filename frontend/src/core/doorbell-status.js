import { CA_DOORBELL_FALLBACK_MS, CA_DOORBELL_GIVE_UP_MS } from './constants.js';
import { caEscape } from './escape.js';
import { caT } from './i18n.js';

// Short ring windows (min. 10 s) would close before the fallback starts (v2.63.4):
// the HA camera joins after 60 % of the window, at least 6 s, at most 15 s
export function caDoorbellDelays(timeoutSeconds) {
  const windowMs = Math.max(10, Number(timeoutSeconds) || 45) * 1000;
  const fallback = Math.min(CA_DOORBELL_FALLBACK_MS, Math.max(6000, Math.round(windowMs * 0.6)));
  const giveUp = Math.max(fallback + 2000, Math.min(CA_DOORBELL_GIVE_UP_MS, windowMs - 2000));
  return { fallback, giveUp };
}

export function caDoorStatus(profiles) {
  const hints = {
    disabled: caT('Aktiviere die klassische KI für diese Betriebsart.'),
    pipeline: caT('Wähle eine Assist-Pipeline.'),
    voice: caT('Richte die Sprachausgabe der Pipeline ein.'),
    speech: caT('Richte die Spracherkennung der Pipeline ein.'),
    agent: caT('Wähle einen lokalen Ollama-Agenten ohne Werkzeuge.'),
    local: caT('Verwende Wyoming für Spracherkennung und Sprachausgabe.'),
    connection: caT('Prüfe Eufy-Verbindung und Seriennummer.'),
  };
  const modes = {
    assisted: caT('Klassische KI (Station)'),
    autonomous: caT('Autonom (Klingel)'),
    off: caT('Aus'),
  };
  if (!Array.isArray(profiles)) return caT('Türassistent nicht verfügbar');
  const incomplete = !profiles.length || profiles.some(p => p.missing);
  const rows = profiles.map(p => `
    <div class="ca-set-row">
      <ha-icon icon="mdi:doorbell"></ha-icon>
      <div class="ca-set-text"><div>${caEscape(p.name)} · ${modes[p.mode] || modes.off}</div>
        ${p.missing ? `<small>${hints[p.missing] || caT('Türassistent nicht verfügbar')}</small>` : ''}
      </div>
    </div>`).join('');
  return `<div class="ca-set-group">${rows || `<div class="ca-set-row">${caT('Keine aktive Klingel eingerichtet.')}</div>`}
    ${incomplete ? `<div class="ca-set-row">
      <a class="chip-btn" style="min-height:44px;display:inline-flex;align-items:center"
        href="/config/integrations/integration/chatassistant">${caT('Türassistent in den Integrationsoptionen einrichten')}</a>
    </div>` : ''}</div>`;
}

