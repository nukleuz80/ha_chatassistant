// Copy text; without a secure context (plain http) show it for copying by hand
async function caCopy(root, text, what = caT('Text')) {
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
const CA_ROOM_RING_TIMEOUT_MS = 45000;

// Keep the wire prefix used by older cards and phone push replies.
const CA_QUICK_REPLY_PREFIX = 'Schnellantwort: ';

function caQuickReplyBody(text) {
  const prefix = [CA_QUICK_REPLY_PREFIX, 'Quick reply: '].find((candidate) => text.startsWith(candidate));
  return prefix ? text.slice(prefix.length) : null;
}

function caChatDisplayText({ text, mid }) {
  // Standard chat messages have an ID, even if they start with the same words.
  if (mid || typeof text !== 'string' || !text.startsWith('⚡ ')) return text;
  const reply = caQuickReplyBody(text.slice('⚡ '.length));
  return reply === null ? text : caT('⚡ Schnellantwort: {0}', reply);
}

function caRejectText(reason) {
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
function caExperimentalBadge() {
  return `<small style="display:inline-block;white-space:nowrap;font-size:0.7rem;font-weight:600;line-height:1.5;
    padding:0 6px;border-radius:1em;border:1px solid var(--warning-color);
    background:color-mix(in srgb,var(--warning-color) 14%,transparent)">${caT('Experimentell')}</small>`;
}

function caEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => CA_ESCAPE_MAP[c]);
}

// Only allow image sources we create ourselves: inline JPEG/PNG/WebP data,
// blob URLs and (signed) snapshot URLs served by the integration.
const CA_SNAPSHOT_PREFIX = '/api/chatassistant/snapshot/';
function caSafeImageSrc(value) {
  if (typeof value !== 'string') return '';
  if (/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(value)) return value;
  if (/^blob:/.test(value)) return value;
  if (value.startsWith(CA_SNAPSHOT_PREFIX) && /^[A-Za-z0-9_./?=&%-]+$/.test(value)) return value;
  return '';
}

// Photos from the file picker: phone pictures are several MB and may be HEIC
// or GIF, which the other side drops; send a JPEG of at most 1280 px instead
function caImageToJpeg(file, maxSide = 1280) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const scale = Math.min(1, maxSide / Math.max(img.naturalWidth || 1, img.naturalHeight || 1));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
      const ctx = canvas.getContext('2d');
      if (!ctx) { reject(new Error('no canvas')); return; }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const data = canvas.toDataURL('image/jpeg', 0.82);
      if (data.startsWith('data:image/jpeg;')) resolve(data); else reject(new Error('no jpeg'));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('unreadable')); };
    img.src = url;
  });
}

