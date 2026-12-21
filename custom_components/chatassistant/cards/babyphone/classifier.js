// Classic worker: MediaPipe loads its Emscripten glue via importScripts.
// Every asset stays on the card's origin and uses its version query.
const asset = name => new URL(name + location.search, location.href).href;

async function start() {
  const { AudioClassifier } = await import(asset('audio_bundle.mjs'));
  const model = await AudioClassifier.createFromOptions({
    wasmLoaderPath: asset('audio_wasm_nosimd_internal.js'),
    wasmBinaryPath: asset('audio_wasm_nosimd_internal.wasm'),
  }, {
    baseOptions: { modelAssetPath: asset('yamnet.tflite') },
    categoryAllowlist: ['Baby cry, infant cry', 'Crying, sobbing', 'Whimper'],
  });
  self.onmessage = ({ data }) => {
    try {
      // One YAMNet frame is 15,600 samples at 16 kHz. MediaPipe resamples.
      const window = data.subarray(0, Math.floor(data.length * 15600 / 16000));
      const [result] = model.classify(window, data.length);
      const scores = result.classifications[0].categories.map(c => c.score);
      self.postMessage({ score: Math.max(0, ...scores) });
    } catch {
      self.postMessage({ failed: true });
    }
  };
  self.postMessage({ ready: true });
}
start().catch(() => self.postMessage({ failed: true }));
