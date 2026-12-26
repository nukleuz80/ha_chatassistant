"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
);
const start = source.indexOf("function caBytesToBase64(");
const end = source.indexOf("\n/** Media a room partner sent", start);
assert.ok(start >= 0 && end > start);

function makeCrypto() {
  const store = new Map();
  const context = {
    atob,
    btoa,
    Blob,
    TextDecoder,
    TextEncoder,
    Uint8Array,
    crypto: crypto.webcrypto,
    safeGetStorage: (_key, fallback = "") => store.get(_key) ?? fallback,
    safeSetStorage: (key, value) => store.set(key, value),
    caT: (text, ...args) => text.replace(/\{(\d+)\}/g, (m, i) => String(args[i] ?? m)),
  };
  vm.createContext(context);
  vm.runInContext(`${source.slice(start, end)}\nthis.CaChatE2ee = CaChatE2ee; CaChatE2ee.seal = caSealKeyBackup;`, context);
  context.CaChatE2ee.store = store;
  return context.CaChatE2ee;
}

test("direct chat payload and file stay encrypted for the recipient", async () => {
  const CaChatE2ee = makeCrypto();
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
  const CaChatE2ee = makeCrypto();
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

const PASSWORD = "Demo-Passwort für Tests";
const reason = (value) => (err) => err.reason === value;

test("a backup makes messages for the former device readable, nothing else", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const [former, fresh, friend] = ["old", "new", "friend"].map((id) => new CaChatE2ee(id));
  const session = await friend.prepare({ old: await former.publicKey() });
  const envelope = await friend.seal(session, { text: "Verlauf" });
  const text = await former.exportKeys(PASSWORD);
  const secret = JSON.parse(store.get("chatassistant_e2ee_old")).d;
  assert.equal(text.includes(secret), false);
  assert.equal(text.includes(PASSWORD), false);
  assert.equal(JSON.parse(text).iterations, 1000000);

  const own = await fresh.publicKey();
  await assert.rejects(fresh.open(envelope, "new"), /nicht für diese Station/);
  assert.equal(await fresh.importKeys(text, PASSWORD), 1);
  assert.equal((await fresh.open(envelope, "new")).payload.text, "Verlauf");
  assert.deepEqual(await fresh.publicKey(), own, "the device keeps its own key");
  assert.equal(await fresh.importKeys(text, PASSWORD), 0, "a second import adds nothing");
  assert.equal(await former.importKeys(text, PASSWORD), 0, "the own key is not added again");

  // The next backup carries the former key along.
  const third = new CaChatE2ee("third");
  assert.equal(await third.importKeys(await fresh.exportKeys(PASSWORD), PASSWORD), 2);
  assert.equal((await third.open(envelope, "third")).payload.text, "Verlauf");
});

test("a new key under the same station id still reads the old messages", async () => {
  const CaChatE2ee = makeCrypto();
  const friend = new CaChatE2ee("friend");
  const before = new CaChatE2ee("tablet");
  const envelope = await friend.seal(await friend.prepare({ tablet: await before.publicKey() }), { text: "Alt" });
  const text = await before.exportKeys(PASSWORD);
  CaChatE2ee.store.delete("chatassistant_e2ee_tablet");
  const after = new CaChatE2ee("tablet");
  await assert.rejects(after.open(envelope, "tablet"), /operation/i);
  assert.equal(await after.importKeys(text, PASSWORD), 1);
  assert.equal((await after.open(envelope, "tablet")).payload.text, "Alt");
});

test("wrong password, damaged and foreign files are told apart", async () => {
  const CaChatE2ee = makeCrypto();
  const text = await new CaChatE2ee("old").exportKeys(PASSWORD);
  const target = new CaChatE2ee("new");
  const file = JSON.parse(text);
  const changed = (values) => JSON.stringify({ ...file, ...values });
  await assert.rejects(target.importKeys(text, `${PASSWORD}!`), reason("password"));
  for (const broken of [
    "", "null", "[]", "{}", text.slice(0, -20), changed({ format: "other" }),
    changed({ data: `AAAA${file.data.slice(4)}` }), changed({ salt: file.iv }), changed({ iv: undefined }),
    changed({ iterations: 1 }), changed({ iterations: 1e12 }), changed({ iterations: 700000 }), changed({ checksum: "" }),
  ]) {
    await assert.rejects(target.importKeys(broken, PASSWORD), reason("damaged"), broken.slice(0, 40));
  }
  await assert.rejects(target.importKeys(changed({ version: 2 }), PASSWORD), reason("unsupported"));
  assert.equal(CaChatE2ee.store.has("chatassistant_e2ee_former_new"), false);
});

test("a cancelled import stores nothing, and a full device can still be backed up", async () => {
  const CaChatE2ee = makeCrypto();
  const { seal, store } = CaChatE2ee;
  const ids = Array.from({ length: 20 }, (_, i) => `d${i}`);
  await Promise.all(ids.map((id) => new CaChatE2ee(id).ensureKeys()));
  const keys = ids.map((id) => ({ id, jwk: JSON.parse(store.get(`chatassistant_e2ee_${id}`)) }));
  const target = new CaChatE2ee("new");
  const file = await seal(keys.slice(1), PASSWORD);
  assert.equal(await target.importKeys(file, PASSWORD, () => false), 0);
  assert.equal(target.formerKeys().length, 0);
  await assert.rejects(target.importKeys(await seal(keys, PASSWORD), PASSWORD), reason("full"));
  assert.equal(await target.importKeys(file, PASSWORD), 19);
  await assert.rejects(target.importKeys(await seal(keys, PASSWORD), PASSWORD), reason("full"));
  // Together with the own key this is the most a file may hold.
  const reader = new CaChatE2ee("reader");
  await assert.rejects(reader.importKeys(await target.exportKeys(PASSWORD), PASSWORD), reason("full"));
  assert.equal(await new CaChatE2ee("new").importKeys(await target.exportKeys(PASSWORD), PASSWORD), 0);
});

test("a correct password does not let invalid keys in", async () => {
  const CaChatE2ee = makeCrypto();
  const { seal, store } = CaChatE2ee;
  const target = new CaChatE2ee("new");
  await Promise.all(["one", "two"].map((id) => new CaChatE2ee(id).ensureKeys()));
  const [one, two] = ["one", "two"].map((id) => JSON.parse(store.get(`chatassistant_e2ee_${id}`)));
  for (const keys of [
    [], "x", [{ id: "one" }], [{ id: "", jwk: one }], [{ id: "one", jwk: { ...one, d: "short" } }],
    [{ id: "one", jwk: { ...one, d: two.d } }], Array(21).fill({ id: "one", jwk: one }),
  ]) {
    await assert.rejects(target.importKeys(await seal(keys, PASSWORD), PASSWORD), reason("damaged"));
  }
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
