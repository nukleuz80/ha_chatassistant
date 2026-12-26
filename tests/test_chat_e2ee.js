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
  vm.runInContext(`${source.slice(start, end)}\nthis.CaChatE2ee = CaChatE2ee; this.tools = { CaKeyTrust, caSafetyNumber, caSdpFingerprints };`, context);
  context.CaChatE2ee.store = store;
  context.CaChatE2ee.tools = context.tools;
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

test("both devices show the same safety number, a swapped key changes it", async () => {
  const CaChatE2ee = makeCrypto();
  const { CaKeyTrust, caSafetyNumber } = CaChatE2ee.tools;
  const digits = async (id) => CaKeyTrust.digits(await new CaChatE2ee(id).publicKey());
  const [a, b, c] = [await digits("a"), await digits("b"), await digits("c")];
  const number = caSafetyNumber(a, b);
  assert.equal(number.length, 12);
  assert.ok(number.every((group) => /^\d{5}$/.test(group)));
  assert.deepEqual([...number], [...caSafetyNumber(b, a)]);
  assert.notDeepEqual([...number], [...caSafetyNumber(a, c)]);
  // Fixed value: a new version must not change numbers that were compared.
  const zero = Buffer.alloc(32).toString("base64url");
  const hash = crypto.createHash("sha256").update("ChatAssistant chat key v1\n").update(Buffer.alloc(64)).digest();
  const expected = [0, 5, 10, 15, 20, 25]
    .map((at) => String(hash.readUIntBE(at, 5) % 100000).padStart(5, "0")).join("");
  assert.equal(await CaKeyTrust.digits({ x: zero, y: zero }), expected);
  assert.throws(() => CaKeyTrust.digits({ x: "AAAA", y: zero }), /Invalid public key/);
});

test("a changed key warns, and blocks a contact that was compared", async () => {
  const CaChatE2ee = makeCrypto();
  const key = (id) => new CaChatE2ee(id).publicKey();
  const [friend, swapped, tablet, extra] = [await key("f"), await key("m"), await key("t"), await key("e")];
  const me = new CaChatE2ee("me");
  const own = { me: await me.publicKey(), tablet };

  let state = await me.checkKeys("f", { f: friend }, own);
  assert.deepEqual([state.changed, state.changedOwn, state.blocked], [false, false, false]);
  assert.deepEqual([state.partners.length, state.own.map((item) => item.id).join()], [1, "tablet"]);

  state = await me.checkKeys("f", { f: swapped }, own);
  assert.deepEqual([state.changed, state.blocked], [true, false]);
  assert.equal((await me.checkKeys("f", { f: swapped }, own)).changed, true, "stays until accepted");
  assert.equal((await me.checkKeys("f", { f: friend }, own)).changed, false);

  me.trust.set("f", [state.partners[0].digits.replace(/./g, "0")]);
  const compared = (await me.checkKeys("f", { f: friend }, own)).partners[0].digits;
  me.trust.set("f", [compared], 2);
  state = await me.checkKeys("f", { f: friend, g: swapped }, own);
  assert.equal(state.blocked, true);
  assert.deepEqual(state.partners.map((item) => [item.fresh, item.compared]).join(";"), "false,true;true,false");
  // Another device of the own account reads along too.
  assert.equal((await me.checkKeys("f", { f: friend }, { ...own, extra })).blocked, true);

  me.acceptKeys("f", state);
  state = await me.checkKeys("f", { f: friend, g: swapped }, own);
  assert.deepEqual([state.changed, state.blocked, state.partners[0].compared, state.partners[1].compared], [false, false, true, false]);
  me.trust.set("f", [compared], 1);
  assert.equal(me.trust.known("f").get(compared), 2, "seeing a key again keeps the check mark");
  me.trust.set("f", [compared], 1, true);
  assert.equal(me.trust.known("f").get(compared), 1);
});

test("a message from a key that was never offered is shown until it is accepted", async () => {
  const CaChatE2ee = makeCrypto();
  const key = (id) => new CaChatE2ee(id).publicKey();
  const [friend, stranger] = [await key("f"), await key("s")];
  const me = new CaChatE2ee("me");
  assert.equal((await me.checkKeys("f", { f: friend }, {}, friend)).changed, false);
  assert.equal((await me.checkKeys("f", { f: friend }, {}, stranger)).changed, true);
  const state = await me.checkKeys("f", { f: friend });
  assert.deepEqual([state.changed, state.partners[1].sender], [true, true]);
  me.acceptKeys("f", state);
  assert.deepEqual([(await me.checkKeys("f", { f: friend })).changed, me.keyStates.get("f").partners.length], [false, 1]);
  // Also when the very first message comes from a key the server does not offer.
  assert.equal((await me.checkKeys("new", { f: friend }, {}, stranger)).changed, true);
});

test("the list of known keys holds public digits only and survives damage", async () => {
  const CaChatE2ee = makeCrypto();
  const me = new CaChatE2ee("me");
  const friend = await new CaChatE2ee("f").publicKey();
  await me.checkKeys("f", { f: friend }, {});
  const saved = CaChatE2ee.store.get("chatassistant_safety_me");
  assert.match(saved, /^\[\["f",\[\["\d{30}",1\]\]\]\]$/);
  for (const broken of ["{", "[1]", "null", '[["f",3]]']) {
    CaChatE2ee.store.set("chatassistant_safety_me", broken);
    assert.equal((await me.checkKeys("f", { f: friend }, {})).changed, false);
  }
  for (let i = 0; i < 80; i++) me.trust.set("f", [String(i).padStart(30, "0")], i === 0 ? 2 : 1);
  assert.equal(me.trust.known("f").size, 60);
  assert.equal(me.trust.known("f").get("0".repeat(30)), 2, "compared keys are kept");
});

test("call fingerprints are read from every media line, in any notation", () => {
  const { caSdpFingerprints } = makeCrypto().tools;
  const line = "a=fingerprint:sha-256 AB:CD:EF";
  assert.equal(caSdpFingerprints(`v=0\r\n${line}\r\nm=video\r\n${line}\r\n`), "sha-256 AB:CD:EF");
  assert.equal(caSdpFingerprints("a=fingerprint:SHA-256 ab:cd:ef\n"), "sha-256 AB:CD:EF");
  // A second certificate in the offer has to change the number.
  assert.equal(caSdpFingerprints(`${line}\na=fingerprint:sha-256 01:02:03`), "sha-256 01:02:03\nsha-256 AB:CD:EF");
  assert.equal(caSdpFingerprints(undefined), "");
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
