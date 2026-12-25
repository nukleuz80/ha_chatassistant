// -60 dB is a quiet room, -10 dB is crying next to the microphone.
function caSoundLevel(rms) {
  return Math.round(Math.max(0, Math.min(100, (20 * Math.log10(rms || 1e-6) + 60) * 2)));
}

// Send complete descriptions over the authenticated local station channel.
// iOS mutes Web Audio and, in the Companion app, WebRTC playback with the
// ring/silent switch unless the page asks for media playback (WebKit 16.4+).
// A running call keeps its own play-and-record session.
function caPlaybackSession(on) {
  const session = globalThis.navigator?.audioSession;
  if (!session) return;
  try {
    if (on && session.type === 'auto') session.type = 'playback';
    else if (!on && session.type === 'playback') session.type = 'auto';
  } catch { /* older WebKit without a writable session type */ }
}

// The baby monitor a parent is listening to, for the lock screen and headset keys.
// Calls take the display over and hand it back in updateMediaSession.
let caBabyMedia = null;

function caShowBabyMedia(name, play) {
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

// WebKit refuses the microphone while the page only asks for playback, for
// example because a baby monitor or the doorbell is playing.
function caCapture(constraints) {
  if (constraints.audio) caPlaybackSession(false);
  return navigator.mediaDevices.getUserMedia(constraints);
}

function caDoorSign() {
  return import(`/chatassistant_card/door-sign.mjs?v=${encodeURIComponent(CA_VERSION)}`);
}

/** Microphone, and camera if wanted, of the chosen devices for a QR doorbell visit. */
async function caDoorSignMedia(video) {
  const pick = async (kind) => {
    const { id } = await caResolveDevice(kind);
    return id ? { deviceId: { ideal: id } } : {};
  };
  const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true, ...await pick('audioinput') };
  if (video) {
    try {
      return await caCapture({ audio, video: { facingMode: 'user', ...await pick('videoinput') } });
    } catch { /* sound only */ }
  }
  return caCapture({ audio });
}

async function caMonitorDescription(pc, description) {
  await pc.setLocalDescription(description);
  if (pc.iceGatheringState !== 'complete') {
    await new Promise((resolve) => {
      const finish = () => {
        clearTimeout(timeout);
        pc.onicegatheringstatechange = null;
        resolve();
      };
      const timeout = setTimeout(finish, 4000);
      pc.onicegatheringstatechange = () => {
        if (pc.iceGatheringState === 'complete') finish();
      };
    });
  }
  return pc.localDescription.sdp;
}

