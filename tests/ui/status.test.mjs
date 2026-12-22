import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { Script } from 'node:vm';

const source = await readFile(new URL(
  '../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url,
), 'utf8');
const script = new Script(`${source}
  Object.assign(this, { CaBabyphone, ChatAssistantCard });
`);

for (const [language, active, paused, dnd, one, two] of [
  ['de', '🟢 Kamera und Mikrofon aktiv', 'Geräuscherkennung pausiert', '🌙 Nicht stören', '(1 Station)', '(2 Stationen)'],
  ['en', '🟢 Camera and microphone active', 'Noise detection paused', '🌙 Do not disturb', '(1 station)', '(2 stations)'],
]) {
  const context = {
    navigator: { language },
    customElements: { get: () => true },
    HTMLElement: class {},
  };
  script.runInNewContext(context);
  const card = context.ChatAssistantCard.prototype;

  test(`Babyphone und Präsenzstatus / ${language}`, async () => {
    const babyphone = context.CaBabyphone.prototype;
    assert.equal(babyphone.cameraStatus(true), active);
    assert.equal(babyphone.cameraStatus(false), `${active} · ${paused}`);
    let options;
    context.caDialog = (_, dialog) => { options = dialog.options; };
    await card._changePresence();
    assert.equal(options.find(option => option.value === 'dnd').label, dnd);
  });

  test(`Hauskonferenz zählt die eigene Station mit / ${language}`, () => {
    const state = { _remoteStreams: new Map() };
    assert.equal(card._conferenceCountLabel.call(state), one);
    state._remoteStreams.set('peer', {});
    assert.equal(card._conferenceCountLabel.call(state), two);
  });
}
