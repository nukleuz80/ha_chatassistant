import { caPlaybackSession } from './playback-session.js';

// WebKit refuses the microphone while the page only asks for playback, for
// example because a baby monitor or the doorbell is playing.
export function caCapture(constraints) {
  if (constraints.audio) caPlaybackSession(false);
  return navigator.mediaDevices.getUserMedia(constraints);
}

