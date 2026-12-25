import { caT } from '../core/i18n.js';

// The baby monitor a parent is listening to, for the lock screen and headset keys.
// Calls take the display over and hand it back in updateMediaSession.
export let caBabyMedia = null;

export function caShowBabyMedia(name, play) {
  const media = globalThis.navigator?.mediaSession;
  if (!media || (!name && !caBabyMedia)) return;
  const own = !media.metadata || media.metadata === caBabyMedia;
  try {
    caBabyMedia = name && typeof MediaMetadata !== 'undefined'
      ? new MediaMetadata({ title: name, artist: caT('Babyphone') }) : null;
    if (own) media.metadata = caBabyMedia;
    // Without a handler, a headset key or an earbud falling out silences the
    // baby. Only the sound button in the view may do that.
    media.setActionHandler('pause', name ? play : null);
    media.setActionHandler('play', name ? play : null);
  } catch { /* optional browser API */ }
}

