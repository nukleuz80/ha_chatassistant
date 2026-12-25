// iOS mutes Web Audio and, in the Companion app, WebRTC playback with the
// ring/silent switch unless the page asks for media playback (WebKit 16.4+).
// A running call keeps its own play-and-record session.
export function caPlaybackSession(on) {
  const session = globalThis.navigator?.audioSession;
  if (!session) return;
  try {
    if (on && session.type === 'auto') session.type = 'playback';
    else if (!on && session.type === 'playback') session.type = 'auto';
  } catch { /* older WebKit without a writable session type */ }
}

