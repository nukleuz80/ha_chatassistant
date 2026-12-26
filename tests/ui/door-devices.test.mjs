// A QR doorbell visit is answered with the chosen camera and microphone, not only asked for them.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const card = process.env.CA_UI_CARD ?? new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const source = await readFile(card, 'utf8');

test('QR-Klingel nimmt die gewählten Geräte und weicht einzeln auf den Standard aus', async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><body>'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream=device-count=2', '--use-fake-ui-for-media-stream', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  try {
    const page = await browser.newPage();
    page.on('pageerror', (err) => { throw err; });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async (text) => {
      const script = document.createElement('script');
      script.textContent = `(() => { ${text}\n Object.assign(window, { visit: caDoorSignMedia, choose: caSetDevicePref }); })()`;
      document.head.append(script);
      const media = navigator.mediaDevices;
      const open = media.getUserMedia.bind(media);
      const list = async (kind) => (await media.enumerateDevices()).filter((d) => d.kind === kind && d.deviceId !== 'default');
      const [mic, camera] = [(await list('audioinput')).at(-1), (await list('videoinput')).at(-1)];
      window.reset = () => {
        window.choose('audioinput', mic.deviceId, mic.label);
        window.choose('videoinput', camera.deviceId, camera.label);
      };
      // Refuse like a browser does: the whole request, without naming the device.
      window.run = async (video, refuse = () => '') => {
        const asked = [];
        media.getUserMedia = async (request) => {
          asked.push(`${request.audio?.deviceId ? 'mic' : 'any'}${request.video ? (request.video.deviceId ? '+camera' : '+any') : ''}`);
          const name = refuse({ mic: !!request.audio?.deviceId, camera: !!request.video?.deviceId, video: !!request.video });
          if (name) throw new DOMException('refused', name);
          return open(request);
        };
        try {
          const stream = await window.visit(video);
          const id = (track) => track?.getSettings().deviceId;
          const [sound, picture] = [stream.getAudioTracks()[0], stream.getVideoTracks()[0]];
          const result = {
            mic: id(sound) === mic.deviceId ? 'chosen' : 'default',
            camera: !picture ? 'none' : id(picture) === camera.deviceId ? 'chosen' : 'default',
            echo: sound.getSettings().echoCancellation, asked,
          };
          stream.getTracks().forEach((track) => track.stop());
          return result;
        } catch (err) {
          return { error: err.name, asked };
        }
      };
      window.reset();
    }, source.slice(0, source.indexOf('class ChatAssistantCard extends')));

    const run = (video, refuse) => page.evaluate(`window.run(${video}, ${refuse ?? '() => ""'})`);
    const got = (mic, camera, ...asked) => ({ mic, camera, echo: true, asked });

    assert.deepEqual(await run(true), got('chosen', 'chosen', 'mic+camera'));
    assert.deepEqual(await run(false), got('chosen', 'none', 'mic'));
    // One of them is in use: the other one stays as chosen.
    assert.deepEqual(await run(true, '(r) => r.camera && "NotReadableError"'), got('chosen', 'default', 'mic+camera', 'mic+any'));
    assert.deepEqual(await run(true, '(r) => r.mic && "NotReadableError"'), got('default', 'chosen', 'mic+camera', 'mic+any', 'any+camera'));
    assert.deepEqual(await run(true, '(r) => (r.mic || r.camera) && "AbortError"'), got('default', 'default', 'mic+camera', 'mic+any', 'any+camera', 'any+any'));
    // No camera works at all: sound only.
    assert.deepEqual(await run(true, '(r) => r.video && "NotReadableError"'), got('chosen', 'none', 'mic+camera', 'mic+any', 'any+camera', 'any+any', 'mic'));
    assert.deepEqual(await run(false, '(r) => r.mic && "NotReadableError"'), got('default', 'none', 'mic', 'any'));
    // A refused permission asks once more for sound only, never for another device.
    assert.deepEqual(await run(true, '(r) => r.video && "NotAllowedError"'), got('chosen', 'none', 'mic+camera', 'mic'));
    assert.deepEqual(await run(true, '() => "NotAllowedError"'), { error: 'NotAllowedError', asked: ['mic+camera', 'mic'] });
    assert.deepEqual(await run(false, '() => "NotAllowedError"'), { error: 'NotAllowedError', asked: ['mic'] });

    // The browser itself refuses an unknown id. Its name is hidden, so the card cannot know.
    await page.evaluate(() => {
      window.enumerate = navigator.mediaDevices.enumerateDevices;
      navigator.mediaDevices.enumerateDevices = async () => [];
      window.choose('videoinput', 'gone', 'Gone');
    });
    assert.deepEqual(await run(true), got('chosen', 'default', 'mic+camera', 'mic+any'));
    // Without a choice nothing is asked twice.
    await page.evaluate(() => {
      navigator.mediaDevices.enumerateDevices = window.enumerate;
      window.choose('audioinput', '');
      window.choose('videoinput', '');
    });
    assert.deepEqual(await run(true), got('default', 'default', 'any+any'));
    assert.deepEqual(await run(true, '(r) => r.video && "NotFoundError"'), got('default', 'none', 'any+any', 'any'));
  } finally { await browser.close(); server.close(); }
});
