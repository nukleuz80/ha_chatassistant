"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { beforeEach, test } = require("node:test");
const { pathToFileURL } = require("node:url");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
);
const load = async () =>
  (await import(pathToFileURL(path.join(__dirname, "../frontend/src/crypto/e2ee.js")).href)).CaChatE2ee;

// Every station keeps its key in the storage of its browser
const store = new Map();
globalThis.window = {
  localStorage: {
    getItem: (key) => store.get(key) ?? null,
    setItem: (key, value) => { store.set(key, value); },
  },
};
beforeEach(async () => {
  store.clear();
  const i18n = await import(pathToFileURL(path.join(__dirname, "../frontend/src/core/i18n.js")).href);
  i18n.caSetLang({ language: "de" });
});

test("direct chat payload and file stay encrypted for the recipient", async () => {
  const CaChatE2ee = await load();
  const sender = new CaChatE2ee("station_a");
  const recipient = new CaChatE2ee("station_b");
  const recipientKey = await recipient.publicKey();
  const session = await sender.prepare({ station_b: recipientKey });
  const envelope = await sender.seal(session, {
    text: "Nur wir zwei",
    image: null,
    media: null,
  });

  assert.notEqual(JSON.stringify(envelope), expectPlainText());
  assert.equal(envelope.ciphertext.includes("Nur wir zwei"), false);

  const opened = await recipient.open(
    envelope,
    "station_b",
    await sender.publicKey(),
  );
  assert.equal(opened.payload.text, "Nur wir zwei");

  const encryptedFile = await sender.encryptBlob(session, new Blob(["secret media"]));
  const decryptedFile = await recipient.decryptBlob(
    opened.contentKey,
    encryptedFile.blob,
    encryptedFile.iv,
  );
  assert.equal(await decryptedFile.text(), "secret media");
});

test("encrypted chat refuses a changed sender key or tampering", async () => {
  const CaChatE2ee = await load();
  const sender = new CaChatE2ee("station_a");
  const recipient = new CaChatE2ee("station_b");
  const attacker = new CaChatE2ee("station_c");
  const session = await sender.prepare({ station_b: await recipient.publicKey() });
  const envelope = await sender.seal(session, { text: "Privat", media: null });

  await assert.rejects(
    recipient.open(envelope, "station_b", await attacker.publicKey()),
    /unerwartet geändert/,
  );

  envelope.ciphertext = `${envelope.ciphertext.slice(0, -2)}AA`;
  await assert.rejects(recipient.open(envelope, "station_b"), /operation/i);
});

test("all intercom chat surfaces use the shared drawer and direct action", () => {
  assert.match(source, /data-chat="\$\{this\._escape\(targetId\)\}"/);
  assert.match(source, /_chatDrawerHtml\(\{ title: caT\('Konferenz-Chat & Medien'\)/);
  assert.match(source, /_chatDrawerHtml\(\{ title: caT\('Chat & Medien · E2EE'\)/);
  // v2.51.1: the direct chat shows only the contact name (compact header)
  assert.match(source, /_chatDrawerHtml\(\{\n\s+title: this\._directChat\.name,/);
  assert.match(source, /standalone: true/);
  // direct chats stay end-to-end encrypted
  assert.match(source, /const secure = Boolean\(target\.direct \|\| !this\._isConference\);/);
});

function expectPlainText() {
  return "Nur wir zwei";
}
