// Classic worker: MediaPipe loads its Emscripten glue via importScripts.
// Every asset stays on the card's origin and uses its version query.
const asset = name => new URL(name + location.search, location.href).href;
const original = ['Baby cry, infant cry', 'Crying, sobbing', 'Whimper'];
const yamnet = '4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf';

const heads = [{ file: 'cry.json', row: 20, category: original[0] }];

async function loadHead({ file, row }, signal) {
  const weights = await fetch(asset(file), { signal });
  if (!weights.ok) throw Error();
  const { model, bias, kernel } = await weights.json();
  if (model !== yamnet || !Number.isInteger(bias) || Math.abs(bias) > 32767 ||
      !Array.isArray(kernel) || kernel.length !== 1024 ||
      !kernel.some(Boolean) ||
      !kernel.every(v => Number.isInteger(v) && Math.abs(v) <= 127)) throw Error();

  return { row, kernel, bias };
}

async function withHeads() {
  const signal = AbortSignal.timeout(10000);
  const rows = await Promise.all(heads.map(head => loadHead(head, signal)));
  const response = await fetch(asset('yamnet.tflite'), { signal });
  if (!response.ok) throw Error();
  const bytes = new Uint8Array(await response.arrayBuffer());
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  if (Array.from(digest, v => v.toString(16).padStart(2, '0')).join('') !== yamnet) throw Error();

  // MediaPipe exposes only class scores. Replace one dense output row in
  // memory, sharing the pooled embedding and sigmoid in the same inference.
  // Tensor offsets and quantization belong to this exact model (see trainer).
  const view = new DataView(bytes.buffer);
  for (const { row, kernel, bias } of rows) {
    bytes.set(kernel, 3652 + row * 1024);
    view.setInt32(1556 + row * 4, bias, true);
  }
  return bytes;
}

async function start() {
  const { AudioClassifier } = await import(asset('audio_bundle.mjs'));
  const create = (baseOptions, categoryAllowlist) => AudioClassifier.createFromOptions({
    wasmLoaderPath: asset('audio_wasm_nosimd_internal.js'),
    wasmBinaryPath: asset('audio_wasm_nosimd_internal.wasm'),
  }, { baseOptions, categoryAllowlist });
  let model;
  try {
    const modelAssetBuffer = await withHeads();
    model = await create({ modelAssetBuffer }, heads.map(head => head.category));
  } catch {
    model = await create({ modelAssetPath: asset('yamnet.tflite') }, original);
  }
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
