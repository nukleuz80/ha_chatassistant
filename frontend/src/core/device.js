import { caFmt, caK, caT, caTable } from './i18n.js';

// A readable default name per device instead of "Wandstation" on every
// one of them (v2.11.47)
export function caDeviceName() {
  const ua = (typeof navigator !== 'undefined' && navigator.userAgent) || '';
  const touchMac = /Macintosh/.test(ua) && typeof navigator !== 'undefined' && navigator.maxTouchPoints > 1;
  if (/iPhone/.test(ua)) return 'iPhone';
  if (/iPad/.test(ua) || touchMac) return 'iPad';
  if (/AmazonWebAppPlatform|Silk|KF[A-Z]{2,4}\b/.test(ua)) return /Echo|AEO/.test(ua) ? caT('Echo Show') : caT('Fire Tablet');
  if (/Android/.test(ua)) return /Mobile/.test(ua) ? caT('Android-Handy') : caT('Android-Tablet');
  if (/Windows/.test(ua)) return caT('Windows-PC');
  if (/Macintosh|Mac OS X/.test(ua)) return 'Mac';
  if (/CrOS/.test(ua)) return caT('Chromebook');
  if (/Linux/.test(ua)) return caT('Linux-PC');
  return caT('Station');
}

export function caIsPreviewCard(el) {
  if (!el) return false;
  if (el._config && el._config.preview) return true;
  try {
    return Boolean(el.closest && el.closest('hui-card-preview'));
  } catch (_err) {
    return false;
  }
}

// Quiet mode and do not disturb with a duration (v2.31.0)
export const CA_QUIET_CHOICES = caTable([
  { value: '1h', label: caK('1 Stunde') },
  { value: '8h', label: caK('8 Stunden') },
  { value: 'morning', label: caK('Bis 7 Uhr') },
  { value: 'always', label: caK('Bis zum Ausschalten') },
]);

// End of a chosen duration in ms, null for "until switched off"
export function caQuietUntil(choice, now = new Date()) {
  if (choice === '1h') return now.getTime() + 3600000;
  if (choice === '8h') return now.getTime() + 8 * 3600000;
  if (choice === 'morning') {
    const end = new Date(now);
    end.setHours(7, 0, 0, 0);
    if (end <= now) end.setDate(end.getDate() + 1);
    return end.getTime();
  }
  return null;
}

// "bis 14:30 Uhr", "bis morgen 07:00 Uhr", "bis zum Ausschalten"
export function caUntilLabel(ms, now = new Date()) {
  if (!ms) return caT('bis zum Ausschalten');
  const end = new Date(ms);
  const time = caFmt({ hour: '2-digit', minute: '2-digit' }).format(end);
  const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diff = Math.round((day(end) - day(now)) / 86400000);
  if (diff === 0) return caT('bis {0} Uhr', time);
  if (diff === 1) return caT('bis morgen {0} Uhr', time);
  return caT('bis {0} {1} Uhr', caFmt({ weekday: 'short', day: '2-digit', month: '2-digit' }).format(end), time);
}

