import { caK, caT, caTable } from './i18n.js';
import { caEscape } from './escape.js';

// Version notice between connection partners (v2.49.0); keep in step with
// PROTOCOL_VERSION, MIN_PROTOCOL_VERSION and PARTNER_FEATURES in const.py
export const CA_PROTOCOL = 1;
export const CA_MIN_PROTOCOL = 1;
export const CA_FEATURES = ['chat', 'call_media', 'guest_conference', 'guest_chat', 'turn_relay', 'chat_extras', 'chat_edit'];
const CA_FEATURE_NAMES = caTable({
  chat: caK('verschlüsselter Chat'),
  call_media: caK('Medien im Anruf-Chat'),
  guest_conference: caK('Gäste in der Hauskonferenz'),
  guest_chat: caK('Chat und Untertitel für Gäste'),
  turn_relay: caK('TURN-Relay für Fernanrufe'),
  chat_extras: caK('Emoji-Reaktionen und Live-Status im Chat'),
  chat_edit: caK('Nachrichten bearbeiten, für alle löschen und anheften'),
});

/** Only plausible version fields of a partner; anything else becomes null. */
export function caCleanPeerVersion(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const version = typeof raw.version === 'string' && /^\d{1,4}\.\d{1,4}\.\d{1,4}([-.+][0-9A-Za-z.-]{1,20})?$/.test(raw.version.trim())
    ? raw.version.trim() : null;
  if (!version) return null;
  const num = (v) => (Number.isInteger(v) && v >= 1 && v <= 9999 ? v : null);
  const features = Array.isArray(raw.features)
    ? raw.features.filter((f) => typeof f === 'string' && /^[a-z0-9_]{1,32}$/.test(f)).slice(0, 32)
    : null;
  return { version, protocol: num(raw.protocol), min_protocol: num(raw.min_protocol), features };
}

/**
 * How a partner's version fits ours: null when nothing needs saying, else
 * { level: info | warn | critical, short, text }. assumeOld: the partner
 * always reports a version since v2.49.0, so silence means an older one.
 */
export function caVersionCompat(peer, ownVersion, { assumeOld = false, name = caT('Der Partner') } = {}) {
  if (!peer || !peer.version) {
    if (!assumeOld) return null;
    return { level: 'info', short: caT('älter'), text: caT('{0} nutzt eine ältere ChatAssistant-Version (vor 2.49), die genaue Version ist unbekannt.', name) };
  }
  const protocol = peer.protocol || 1;
  const minProtocol = peer.min_protocol || 1;
  if (minProtocol > CA_PROTOCOL) {
    return { level: 'critical', short: `v${peer.version}`, text: caT('{0} nutzt v{1} und versteht diese Version (v{2}) nicht mehr. Bitte hier ChatAssistant aktualisieren.', name, peer.version, ownVersion) };
  }
  if (protocol < CA_MIN_PROTOCOL) {
    return { level: 'critical', short: `v${peer.version}`, text: caT('{0} nutzt v{1}, das ist zu alt für eine Verbindung mit v{2}. Der Partner muss ChatAssistant aktualisieren.', name, peer.version, ownVersion) };
  }
  if (Array.isArray(peer.features)) {
    const missing = CA_FEATURES.filter((f) => !peer.features.includes(f));
    if (missing.length) {
      return { level: 'warn', short: `v${peer.version}`, text: caT('{0} nutzt v{1}. Dort fehlt noch: {2}. Anrufe gehen trotzdem.', name, peer.version, missing.map((f) => CA_FEATURE_NAMES[f] || f).join(', ')) };
    }
  }
  if (peer.version !== ownVersion) {
    return { level: 'info', short: `v${peer.version}`, text: caT('{0} nutzt v{1}, hier läuft v{2}. Alles funktioniert trotzdem.', name, peer.version, ownVersion) };
  }
  return null;
}

/** Small chip next to a name; empty when the versions fit. */
export function caVersionChip(compat) {
  if (!compat) return '';
  const icon = compat.level === 'critical' ? 'mdi:alert-octagon-outline' : (compat.level === 'warn' ? 'mdi:alert-outline' : 'mdi:information-outline');
  return ` <span class="ca-ver-chip ${compat.level}" title="${caEscape(compat.text)}" aria-label="${caEscape(compat.text)}"><ha-icon class="ca-i" icon="${icon}"></ha-icon>${caEscape(compat.short)}</span>`;
}

