import { caT } from './i18n.js';
import { caDialog, caToast } from '../ui/dialogs.js';

// Copy text; without a secure context (plain http) show it for copying by hand
export async function caCopy(root, text, what = caT('Text')) {
  try {
    if (!navigator.clipboard || !window.isSecureContext) throw new Error('no clipboard');
    await navigator.clipboard.writeText(text);
    caToast(root, caT('{0} kopiert.', what), 'success', 2500);
  } catch (err) {
    await caDialog(root, {
      title: caT('{0} kopieren', what),
      message: caT('Der Browser erlaubt hier kein automatisches Kopieren. Bitte markieren und kopieren:'),
      pre: text,
      confirmText: caT('Fertig'),
      cancelText: null,
    });
  }
}

// Why a call did not happen, in words instead of signaling codes
// Same as CALL_RING_TIMEOUT in Home Assistant (const.py)
export const CA_ROOM_RING_TIMEOUT_MS = 45000;

// Keep the wire prefix used by older cards and phone push replies.
export const CA_QUICK_REPLY_PREFIX = 'Schnellantwort: ';

function caQuickReplyBody(text) {
  const prefix = [CA_QUICK_REPLY_PREFIX, 'Quick reply: '].find((candidate) => text.startsWith(candidate));
  return prefix ? text.slice(prefix.length) : null;
}

export function caChatDisplayText({ text, mid }) {
  // Standard chat messages have an ID, even if they start with the same words.
  if (mid || typeof text !== 'string' || !text.startsWith('⚡ ')) return text;
  const reply = caQuickReplyBody(text.slice('⚡ '.length));
  return reply === null ? text : caT('⚡ Schnellantwort: {0}', reply);
}

export function caRejectText(reason) {
  const texts = {
    declined: caT('Anruf abgelehnt.'),
    busy: caT('Besetzt – die Station telefoniert gerade.'),
    all_declined: caT('Alle Stationen haben abgelehnt.'),
    no_answer: caT('Niemand hat abgenommen.'),
  };
  if (texts[reason]) return texts[reason];
  if (!reason) return texts.declined;
  const reply = caQuickReplyBody(reason);
  if (reply !== null) return caT('Schnellantwort: {0}', reply).replace(': ', ':\n');
  return caT('Anruf abgelehnt ({0}).', reason.slice(0, 80));
}

// Shared by the card, messenger and bridge shadow roots.
export function caExperimentalBadge() {
  return `<small style="display:inline-block;white-space:nowrap;font-size:0.7rem;font-weight:600;line-height:1.5;
    padding:0 6px;border-radius:1em;border:1px solid var(--warning-color);
    background:color-mix(in srgb,var(--warning-color) 14%,transparent)">${caT('Experimentell')}</small>`;
}

