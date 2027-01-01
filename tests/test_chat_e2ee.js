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
  const secret = JSON.parse(store.get("chatassistant_chatkey:anon:old")).d;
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
  CaChatE2ee.store.delete("chatassistant_chatkey:anon:tablet");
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
    "", "null", "[]", "{}", " ".repeat(100000) + text, text.slice(0, -20), changed({ format: "other" }),
    changed({ data: `AAAA${file.data.slice(4)}` }), changed({ salt: file.iv }), changed({ iv: undefined }),
    changed({ iterations: 1 }), changed({ iterations: 1e12 }), changed({ iterations: 700000 }), changed({ checksum: "" }),
  ]) {
    await assert.rejects(target.importKeys(broken, PASSWORD), reason("damaged"), broken.slice(0, 40));
  }
  await assert.rejects(target.importKeys(changed({ version: 2 }), PASSWORD), reason("unsupported"));
  assert.equal(CaChatE2ee.store.has("chatassistant_chatkeys_former:anon:new"), false);
});

test("a cancelled import stores nothing, and a full device can still be backed up", async () => {
  const CaChatE2ee = makeCrypto();
  const { seal, store } = CaChatE2ee;
  const ids = Array.from({ length: 20 }, (_, i) => `d${i}`);
  await Promise.all(ids.map((id) => new CaChatE2ee(id).ensureKeys()));
  const keys = ids.map((id) => ({ id, jwk: JSON.parse(store.get(`chatassistant_chatkey:anon:${id}`)) }));
  const target = new CaChatE2ee("new");
  const file = await seal(keys.slice(1), PASSWORD);
  assert.equal(await target.importKeys(file, PASSWORD, () => false), 0);
  assert.equal(target.formerKeys().length, 0);
  assert.equal(store.has(target.ownName), false, "cancel before creating a local key");
  await assert.rejects(target.importKeys(await seal(keys, PASSWORD), PASSWORD), reason("full"));
  assert.equal(await target.importKeys(file, PASSWORD), 19);
  await assert.rejects(target.importKeys(await seal(keys, PASSWORD), PASSWORD), reason("full"));
  // Together with the own key this is the most a file may hold.
  const reader = new CaChatE2ee("reader");
  await assert.rejects(reader.importKeys(await target.exportKeys(PASSWORD), PASSWORD), reason("full"));
  assert.equal(await new CaChatE2ee("new").importKeys(await target.exportKeys(PASSWORD), PASSWORD), 0);
});

test("duplicate entries take one slot and blocked storage never reports success", async () => {
  const CaChatE2ee = makeCrypto();
  const { store, seal } = CaChatE2ee;
  const source = new CaChatE2ee("old");
  await source.ensureKeys();
  const item = { id: "old", jwk: JSON.parse(store.get(source.ownName)) };
  const backup = await seal([item, item], PASSWORD);
  const target = new CaChatE2ee("new");
  assert.equal(await target.importKeys(backup, PASSWORD), 1);
  assert.equal(target.formerKeys().length, 1);

  const blocked = new CaChatE2ee("blocked");
  store.set = () => {};
  await assert.rejects(blocked.exportKeys(PASSWORD), reason("empty"));
  await assert.rejects(blocked.importKeys(backup, PASSWORD), reason("storage"));
  assert.equal(blocked.formerKeys().length, 0);
});

test("each account has its own key; the shared one goes to the first and stays readable", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const friend = new CaChatE2ee("friend", "f");
  const before = new CaChatE2ee("tablet", "x");
  const old = await friend.seal(await friend.prepare({ tablet: await before.publicKey() }), { text: "Alt" });
  const shared = store.get("chatassistant_chatkey:x:tablet");
  store.clear();
  store.set("chatassistant_e2ee_tablet", shared);

  const anna = new CaChatE2ee("tablet", "anna");
  const ben = new CaChatE2ee("tablet", "ben");
  assert.equal((await anna.publicKey()).x, JSON.parse(shared).x);
  assert.notEqual((await ben.publicKey()).x, JSON.parse(shared).x);
  for (const account of [anna, ben]) assert.equal((await account.open(old, "tablet")).payload.text, "Alt");
  assert.equal((await new CaChatE2ee("tablet", "ben").publicKey()).x, (await ben.publicKey()).x);

  // A backup only holds keys of its own account.
  await anna.importKeys(await new CaChatE2ee("second").exportKeys(PASSWORD), PASSWORD);
  assert.equal(ben.formerKeys().length, 0);
  const reader = new CaChatE2ee("reader", "r");
  assert.equal(await reader.importKeys(await ben.exportKeys(PASSWORD), PASSWORD), 1);
  await assert.rejects(reader.open(old, "tablet"));
});

test("station names never share a storage place", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const [plain, tricky, source] = ["tablet", "former_tablet", "source"].map((id) => new CaChatE2ee(id));
  const own = await tricky.publicKey();
  await plain.importKeys(await source.exportKeys(PASSWORD), PASSWORD);
  assert.deepEqual(await new CaChatE2ee("former_tablet").publicKey(), own);
  assert.equal(plain.formerKeys().length, 1);
  assert.equal(new Set(store.keys()).size, 4);
});

test("two tabs starting together use the same key", async () => {
  const CaChatE2ee = makeCrypto();
  const tabs = [new CaChatE2ee("tablet"), new CaChatE2ee("tablet")];
  const [one, two] = await Promise.all(tabs.map((tab) => tab.publicKey()));
  assert.deepEqual(one, two);
});

test("deleted browser data are gone from memory, and the backup can be read again", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const device = new CaChatE2ee("tablet");
  const friend = new CaChatE2ee("friend");
  const before = await device.publicKey();
  const old = await friend.seal(await friend.prepare({ tablet: before }), { text: "Alt" });
  const backup = await device.exportKeys(PASSWORD);
  store.clear();
  device.forget();
  await assert.rejects(device.open(old, "tablet"));
  assert.notDeepEqual(await device.publicKey(), before);
  assert.equal(await device.importKeys(backup, PASSWORD), 1);
  assert.equal((await new CaChatE2ee("tablet").open(old, "tablet")).payload.text, "Alt");
});

test("one damaged imported key does not stop the valid ones", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const [device, former, friend] = ["tablet", "old", "friend"].map((id) => new CaChatE2ee(id));
  await device.importKeys(await former.exportKeys(PASSWORD), PASSWORD);
  const name = "chatassistant_chatkeys_former:anon:tablet";
  const [good] = JSON.parse(store.get(name));
  store.set(name, JSON.stringify([{ id: "broken", jwk: { ...good.jwk, d: "x" } }, good]));
  await assert.rejects(device.exportKeys(PASSWORD), reason("invalidStoredKey"));
  const open = async (recipients) => (await device.open(
    await friend.seal(await friend.prepare(recipients), { text: "Lesbar" }), "tablet",
  )).payload.text;
  const key = await former.publicKey();
  assert.equal(await open({ tablet: await device.publicKey(), broken: key }), "Lesbar");
  assert.equal(await open({ broken: key, old: key }), "Lesbar");
});

test("the history keeps its order when older messages become readable", () => {
  const from = source.indexOf("  restoreMessages(threadId");
  const body = source.slice(from, source.indexOf("\n  }\n", from) + 4);
  const chat = vm.runInNewContext(`({ ${body},
    list: [{ mid: "1" }, { mid: "3" }, { mid: "live" }], _threads: new Map(), _activeThread: "a",
    _threadMessages() { return this.list; }, pinned: () => null })`);
  chat.restoreMessages("a", [{ mid: "1", ts: 1 }, { mid: "2", ts: 2 }, { mid: "3", ts: 3 }, { text: "ohne", ts: 4 }]);
  const order = chat._messages.map((message) => message.mid || message.text);
  assert.deepEqual([...order], ["1", "2", "3", "ohne", "live"]);
});

test("a correct password does not let invalid keys in", async () => {
  const CaChatE2ee = makeCrypto();
  const { seal, store } = CaChatE2ee;
  const target = new CaChatE2ee("new");
  await Promise.all(["one", "two"].map((id) => new CaChatE2ee(id).ensureKeys()));
  const [one, two] = ["one", "two"].map((id) => JSON.parse(store.get(`chatassistant_chatkey:anon:${id}`)));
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
