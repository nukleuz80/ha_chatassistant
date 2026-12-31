// Classic worker: MediaPipe loads its Emscripten glue via importScripts.
// Every asset stays on the card's origin and uses its version query.
const asset = name => new URL(name + location.search, location.href).href;
const original = [20, 19, 21]; // Baby cry, Crying/sobbing, Whimper
const yamnet = '4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf';

let base, personal, dog, dense, biases;
let selected = [];

function validate({ model, bias, kernel }) {
  if (model !== yamnet || !Number.isInteger(bias) || Math.abs(bias) > 32767 ||
      !Array.isArray(kernel) || kernel.length !== 1024 ||
      !kernel.some(Boolean) ||
      !kernel.every(v => Number.isInteger(v) && Math.abs(v) <= 127)) throw Error();

  return { kernel, bias };
}

// What ratings taught about dogs, on top of the classes YAMNet already has.
function validateDog({ model, bias, kernel, limit }) {
  if (model !== yamnet || !Number.isFinite(bias) || !(limit >= 0) || kernel?.length !== 1024 ||
      !kernel.every(v => Math.abs(v) <= 127)) throw Error();
  return { bias, kernel, limit };
}

async function embeddingModel() {
  const signal = AbortSignal.timeout(10000);
  const weights = await fetch(asset('cry.json'), { signal });
  if (!weights.ok) throw Error();
  base = validate(await weights.json());
  const response = await fetch(asset('yamnet.tflite'), { signal });
  if (!response.ok) throw Error();
  const bytes = new Uint8Array(await response.arrayBuffer());
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  if (Array.from(digest, v => v.toString(16).padStart(2, '0')).join('') !== yamnet) throw Error();

  // Only for the digest above. Expose pooled tensor 115 directly through
  // the existing float output. Skip dense and sigmoid, keep DEQUANTIZE.
  // Keep the original classifier rows before handing the graph to WASM.
  biases = new DataView(bytes.slice(1556, 1556 + 521 * 4).buffer);
  dense = new Int8Array(bytes.slice(3652, 3652 + 521 * 1024).buffer);
  const view = new DataView(bytes.buffer);
  view.setUint32(3836240, 45, true); // operator vector length
  const last = 3836244 + 44 * 4;
  view.setUint32(last, 3836432 - last, true); // operator 46
  view.setUint32(3836460, 115, true); // input of DEQUANTIZE
  view.setUint32(3839692, 1024, true); // output shape
  view.setUint32(912, 0, true); // remove 521-class label association
  return bytes;
}

function classify(categories) {
  const embedding = new Float32Array(1024);
  if (categories.length !== embedding.length) throw Error();
  // MediaPipe sorts by score, so restore the original feature order.
  for (const { index, score } of categories) embedding[index] = score;
  const features = Int16Array.from(embedding, v => Math.round(v / 0.022328350692987442));
  const { kernel, bias } = personal ?? base;
  const scores = {};
  for (const index of selected) {
    scores[index] = predict(features, dense, biases.getInt32(index * 4, true), index * 1024);
  }
  const shift = dog ? Math.min(dog.limit, dog.kernel.reduce((sum, v, i) => sum + v * embedding[i], dog.bias)) : 0;
  return { score: predict(features, kernel, bias, 0), embedding, scores, dog: shift };
}

function predict(features, kernel, bias, offset) {
  let sum = bias;
  for (let i = 0; i < features.length; i++) sum += features[i] * kernel[offset + i];
  // Match the dense and sigmoid quantization of tensors 118 and 119.
  const scale = 0.3471774756908417;
  const logit = Math.max(-228, Math.min(27, Math.round(sum * 0.0006104888743720949 / scale)));
  return Math.min(255, Math.round(256 / (1 + Math.exp(-logit * scale)))) / 256;
}

async function start() {
  const { AudioClassifier } = await import(asset('audio_bundle.mjs'));
  const create = baseOptions => AudioClassifier.createFromOptions({
    wasmLoaderPath: asset('audio_wasm_nosimd_internal.js'),
    wasmBinaryPath: asset('audio_wasm_nosimd_internal.wasm'),
  }, { baseOptions });
  let model;
  try {
    const modelAssetBuffer = await embeddingModel();
    model = await create({ modelAssetBuffer });
  } catch {
    base = null;
    model = await create({ modelAssetPath: asset('yamnet.tflite') });
  }
  self.onmessage = ({ data }) => {
    if (data.classes) {
      selected = data.classes;
      return;
    }
    if ('weights' in data) {
      try { personal = data.weights ? validate(data.weights) : null; }
      catch { personal = null; } // Incompatible personal head, keep the bundled one.
      try { dog = data.dog ? validateDog(data.dog) : null; }
      catch { dog = null; }
      return;
    }
    try {
      // One YAMNet frame is 15,600 samples at 16 kHz. MediaPipe resamples.
      const window = data.subarray(0, Math.floor(data.length * 15600 / 16000));
      const [result] = model.classify(window, data.length);
      const { categories } = result.classifications[0];
      if (base) return self.postMessage(classify(categories));
      const scores = Object.fromEntries(categories.map(c => [c.index, c.score]));
      self.postMessage({ score: Math.max(...original.map(i => scores[i] ?? 0)), scores });
    } catch {
      self.postMessage({ failed: true });
    }
  };
  self.postMessage({ ready: true });
}
start().catch(() => self.postMessage({ failed: true }));
