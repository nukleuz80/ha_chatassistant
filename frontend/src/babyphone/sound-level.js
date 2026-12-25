// -60 dB is a quiet room, -10 dB is crying next to the microphone.
export function caSoundLevel(rms) {
  return Math.round(Math.max(0, Math.min(100, (20 * Math.log10(rms || 1e-6) + 60) * 2)));
}

// Send complete descriptions over the authenticated local station channel.
