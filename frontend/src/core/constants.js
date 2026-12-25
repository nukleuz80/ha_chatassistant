// ---- Chat extras: reactions, typed/spoken, live status (v2.50.0) ----------
export const CA_REACTIONS = ['👍', '❤️', '😂', '😮', '😢', '🙏'];
export const CA_EMOJI_PICKER = [
  '😀', '😁', '😂', '🤣', '😊', '😍', '😘', '😎', '🤔', '😅', '😉', '🙃',
  '😮', '😢', '😭', '😡', '🥳', '😴', '🤗', '🙈', '👍', '👎', '👏', '🙏',
  '💪', '👋', '🤝', '✌️', '❤️', '🧡', '💛', '💚', '💙', '💜', '🔥', '⭐',
  '🎉', '🎂', '🎁', '☕', '🍕', '🍺', '🏠', '🚗', '⚽', '🐶', '🐱', '☀️',
  '🌧️', '❄️', '🎄', '✅', '❌', '❓', '💤', '📷',
];
export const CA_EMOJI_RE = /^\p{Extended_Pictographic}[\p{Extended_Pictographic}\u200d\ufe0f\u{1F3FB}-\u{1F3FF}]{0,7}$/u;
export const CA_CHAT_ACTIVITY_MS = 7000; // a status without refresh disappears after this
export const CA_CHAT_ACTIVITY_SEND_MS = 4000; // how often a running status is repeated
export const CA_DOORBELL_FALLBACK_MS = 15000; // slow go2rtc streams (Eufy ~6–10 s) get time before the HA camera joins
export const CA_DOORBELL_GIVE_UP_MS = 25000; // then say so, but keep both players trying
export const CA_CAMERA_VIEW_MS = 120000;
