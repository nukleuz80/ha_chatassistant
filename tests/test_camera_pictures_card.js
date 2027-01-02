"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
).replace(/\r\n/g, "\n");

function section(start, end) {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from);
  assert.ok(from >= 0 && to > from, start);
  return source.slice(from, to);
}

test("caCameraActionsHtml renders take-picture button only for admins", () => {
  const context = {
    caT: (t) => t,
    caCameraTilesHtml: (body) => `<div>${body}</div>`,
    caCameraSayHtml: () => "",
  };
  const { caCameraActionsHtml } = vm.runInNewContext(
    `${section("function caCameraActionsHtml(", "/**\n * Speak through")}\n({ caCameraActionsHtml })`,
    context,
  );
  const userHtml = caCameraActionsHtml({ doorbell: false, picture: false });
  assert.equal(userHtml.includes("cameraTakePicture"), false);
  const adminHtml = caCameraActionsHtml({ doorbell: true, picture: true });
  assert.match(adminHtml, /id="cameraTakePicture"/);
  assert.match(adminHtml, /id="cameraPictureView"/);
  assert.match(adminHtml, /id="cameraPictureSend"/);
});

test("caBindCameraPicture takes a picture, shows thumbnail, and opens send dialog with nothing preselected", async () => {
  const calls = [];
  const makeEl = (id = "") => ({
    id,
    hidden: true,
    disabled: false,
    src: "",
    innerHTML: "",
    checked: false,
    value: "",
    dataset: {},
    style: {},
    onclick: null,
    onchange: null,
    listeners: {},
    addEventListener(ev, fn) { this.listeners[ev] = fn; },
    close() {},
    remove() {},
    showModal() {},
    querySelector(sel) {
      if (sel === ".modal-close") return makeEl("close");
      if (sel === "#sendPicCancel") return makeEl("cancel");
      if (sel === "#sendPicSubmit") return submitBtn;
      return makeEl(sel);
    },
    querySelectorAll(sel) {
      if (sel === 'input[type="checkbox"]') return checkboxes;
      if (sel === "[data-target-status]") return statusNodes;
      return [];
    },
  });

  const btn = makeEl("cameraTakePicture");
  const box = makeEl("cameraPictureResult");
  const thumb = makeEl("cameraPictureThumb");
  const viewBtn = makeEl("cameraPictureView");
  const sendBtn = makeEl("cameraPictureSend");
  const submitBtn = makeEl("sendPicSubmit");
  submitBtn.disabled = true;
  const phoneBox = Object.assign(makeEl(), { value: "notify.mobile_app_pixel", checked: false });
  const checkboxes = [phoneBox];
  const statusNodes = [Object.assign(makeEl(), { dataset: { targetStatus: "notify.mobile_app_pixel" }, textContent: "" })];

  const rootMap = {
    "#cameraTakePicture": btn,
    "#cameraPictureResult": box,
    "#cameraPictureThumb": thumb,
    "#cameraPictureView": viewBtn,
    "#cameraPictureSend": sendBtn,
  };
  const root = { querySelector: (sel) => rootMap[sel] || null };
  const appended = [];
  const shadowRoot = { append: (el) => appended.push(el) };
  const hass = {
    async callWS(msg) {
      calls.push(msg);
      if (msg.type === "chatassistant/camera_picture") {
        return { filename: "cam_123.jpg", url: "/api/chatassistant/snapshot/cam_123.jpg", timestamp: 1 };
      }
      if (msg.type === "chatassistant/camera_picture_targets") {
        return { phones: [{ id: "notify.mobile_app_pixel", name: "Pixel" }], chats: [] };
      }
      if (msg.type === "chatassistant/camera_picture_send") {
        return { results: [{ target: "notify.mobile_app_pixel", status: "sent" }] };
      }
      return {};
    },
  };

  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast() {},
    caDialog: async () => false,
    caSignedUrls: () => ({ get: async (_h, url) => `${url}?authSig=test` }),
    document: { createElement: () => makeEl("dialog") },
  };
  const { caBindCameraPicture } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPicture })`,
    context,
  );

  caBindCameraPicture(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getProfileId: () => "cam1",
    shadowRoot,
  });

  await btn.onclick();
  assert.equal(calls[0].type, "chatassistant/camera_picture");
  assert.deepEqual({ ...calls[0] }, { type: "chatassistant/camera_picture", station_id: "st1", profile_id: "cam1" });
  assert.equal(box.hidden, false);
  assert.equal(thumb.src, "/api/chatassistant/snapshot/cam_123.jpg?authSig=test");

  await sendBtn.onclick();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(appended.length, 1);
  assert.equal(submitBtn.disabled, true, "nothing preselected so Send starts disabled");

  phoneBox.checked = true;
  phoneBox.onchange();
  assert.equal(submitBtn.disabled, false);

  await submitBtn.onclick();
  assert.equal(calls[2].type, "chatassistant/camera_picture_send");
  assert.deepEqual([...calls[2].targets], ["notify.mobile_app_pixel"]);
  assert.equal(statusNodes[0].textContent, "Gesendet");
  assert.equal(phoneBox.checked, false, "sent recipient is unticked");
  assert.equal(phoneBox.disabled, true, "sent recipient is locked");
  assert.equal(submitBtn.disabled, true, "Send button locked when nothing else selected");
});

test("caCameraActionsHtml renders picture toggles only for admins and hides button when disabled", () => {
  const context = {
    caT: (t) => t,
    caCameraTilesHtml: (body) => `<div>${body}</div>`,
    caCameraSayHtml: () => "",
  };
  const { caCameraActionsHtml } = vm.runInNewContext(
    `${section("function caCameraActionsHtml(", "/**\n * Speak through")}\n({ caCameraActionsHtml })`,
    context,
  );
  const nonAdmin = caCameraActionsHtml({ doorbell: true, picture: false, canTogglePictures: false });
  assert.equal(nonAdmin.includes("cameraToggleTakePictures"), false);
  assert.equal(nonAdmin.includes("cameraToggleRingPicture"), false);

  const camAdminOff = caCameraActionsHtml({
    doorbell: false,
    picture: false,
    canTogglePictures: true,
    takePictures: false,
  });
  assert.equal(camAdminOff.includes("cameraTakePicture"), false);
  assert.match(camAdminOff, /id="cameraToggleTakePictures"/);
  assert.equal(camAdminOff.includes("cameraToggleRingPicture"), false);

  const bellAdmin = caCameraActionsHtml({
    doorbell: true,
    picture: true,
    canTogglePictures: true,
    takePictures: true,
    ringPicture: true,
  });
  assert.match(bellAdmin, /id="cameraTakePicture"/);
  assert.match(bellAdmin, /id="cameraToggleTakePictures" checked/);
  assert.match(bellAdmin, /id="cameraToggleRingPicture" checked/);
});

test("caBindCameraPictureSettings saves toggles via WS and triggers update", async () => {
  const calls = [];
  let updated = 0;
  const takeEl = { checked: true, disabled: false, onchange: null };
  const ringEl = { checked: false, disabled: false, onchange: null };
  const root = {
    querySelector: (sel) => (sel === "#cameraToggleTakePictures" ? takeEl : sel === "#cameraToggleRingPicture" ? ringEl : null),
  };
  const camera = { id: "bell1", take_pictures: true, ring_picture: false };
  const hass = {
    async callWS(msg) {
      calls.push(msg);
      return {
        take_pictures: msg.take_pictures ?? camera.take_pictures,
        ring_picture: msg.ring_picture ?? camera.ring_picture,
      };
    },
  };
  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast() {},
    caDialog: async () => false,
    caSignedUrls: () => ({ get: async (_h, url) => url }),
    document: { createElement: () => ({}) },
  };
  const { caBindCameraPictureSettings } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPictureSettings })`,
    context,
  );
  caBindCameraPictureSettings(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getCamera: () => camera,
    shadowRoot: {},
    onUpdated: () => { updated += 1; },
  });

  takeEl.checked = false;
  await takeEl.onchange();
  assert.deepEqual({ ...calls[0] }, {
    type: "chatassistant/camera_picture_settings",
    station_id: "st1",
    profile_id: "bell1",
    take_pictures: false,
  });
  assert.equal(camera.take_pictures, false);
  assert.equal(updated, 1);

  ringEl.checked = true;
  await ringEl.onchange();
  assert.deepEqual({ ...calls[1] }, {
    type: "chatassistant/camera_picture_settings",
    station_id: "st1",
    profile_id: "bell1",
    ring_picture: true,
  });
  assert.equal(camera.ring_picture, true);
  assert.equal(updated, 2);
});

test("caOpenPicturesDialog loads pages, filters, and bulk deletes", async () => {
  const calls = [];
  const makeNode = (id = "") => ({
    id,
    hidden: false,
    disabled: false,
    src: "",
    innerHTML: "",
    textContent: "",
    value: "",
    style: {},
    children: [],
    onclick: null,
    onchange: null,
    append(...nodes) { this.children.push(...nodes); },
    addEventListener() {},
    close() {},
    remove() {},
    showModal() {},
    querySelector(sel) { return nodes[sel] || makeNode(sel); },
    querySelectorAll() { return []; },
  });
  const nodes = {
    ".modal-close": makeNode("close"),
    "#picsStats": makeNode("stats"),
    "#picsFilterCam": makeNode("cam"),
    "#picsFilterKind": makeNode("kind"),
    "#picsSelectBtn": makeNode("select"),
    "#picsDeleteSelBtn": makeNode("delSel"),
    "#picsGrid": makeNode("grid"),
    "#picsMoreBtn": makeNode("more"),
  };
  const dialogEl = makeNode("dialog");
  dialogEl.querySelector = (sel) => nodes[sel] || makeNode(sel);
  const shadowRoot = { append() {} };
  const hass = {
    async callWS(msg) {
      calls.push(msg);
      if (msg.type === "chatassistant/camera_pictures") {
        return {
          items: [
            {
              filename: "cam_1.jpg",
              url: "/api/chatassistant/snapshot/cam_1.jpg",
              thumb_url: "/api/chatassistant/snapshot/cam_1.jpg?thumb=1",
              profile_id: "cam1",
              camera_name: "Front",
              kind: "manual",
              timestamp: 1700000000,
              kept: false,
              size_bytes: 1024,
            },
          ],
          total: 1,
          filtered_total: 1,
          has_more: false,
          stats: { total_count: 1, total_bytes: 1024, kept_count: 0, keep_max: 50, retention_days: 14 },
          cameras: [{ id: "cam1", name: "Front" }],
        };
      }
      return {};
    },
  };
  const context = {
    caT: (t, ...args) => t.replace(/\{(\d+)\}/g, (_, i) => args[i] ?? ""),
    caEscape: (t) => String(t),
    caToast() {},
    caDialog: async () => true,
    caSignedUrls: () => ({ get: async (_h, url) => `${url}?authSig=ok` }),
    document: { createElement: (tag) => (tag === "dialog" ? dialogEl : makeNode(tag)) },
  };
  const { caOpenPicturesDialog } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caOpenPicturesDialog })`,
    context,
  );

  await caOpenPicturesDialog({ hass, shadowRoot, stationId: "st1" });
  assert.equal(calls[0].type, "chatassistant/camera_pictures");
  assert.equal(calls[0].limit, 24);
  assert.match(nodes["#picsStats"].textContent, /1 Bilder/);
  assert.equal(nodes["#picsMoreBtn"].hidden, true);
});

test("caBindCameraPicture keeps original picture when second capture happens and locks send button while sending", async () => {
  let resolveSend;
  const calls = [];
  const makeEl = (id = "") => ({
    id,
    hidden: true,
    disabled: false,
    src: "",
    checked: false,
    value: "",
    dataset: {},
    onclick: null,
    onchange: null,
    addEventListener() {},
    close() {},
    remove() {},
    showModal() {},
    querySelector(sel) {
      if (sel === ".modal-close") return makeEl("close");
      if (sel === "#sendPicCancel") return makeEl("cancel");
      if (sel === "#sendPicSubmit") return submitBtn;
      return makeEl(sel);
    },
    querySelectorAll(sel) {
      if (sel === 'input[type="checkbox"]') return checkboxes;
      if (sel === "[data-target-status]") return [];
      return [];
    },
  });
  const btn = makeEl("cameraTakePicture");
  const box = makeEl("cameraPictureResult");
  const thumb = makeEl("cameraPictureThumb");
  const viewBtn = makeEl("cameraPictureView");
  const sendBtn = makeEl("cameraPictureSend");
  const submitBtn = makeEl("sendPicSubmit");
  const box1 = Object.assign(makeEl(), { value: "notify.mobile_app_p1", checked: false });
  const box2 = Object.assign(makeEl(), { value: "notify.mobile_app_p2", checked: false });
  const checkboxes = [box1, box2];
  const rootMap = {
    "#cameraTakePicture": btn,
    "#cameraPictureResult": box,
    "#cameraPictureThumb": thumb,
    "#cameraPictureView": viewBtn,
    "#cameraPictureSend": sendBtn,
  };
  const root = { querySelector: (sel) => rootMap[sel] || null };
  let count = 0;
  let resolveDialog;
  const hass = {
    async callWS(msg) {
      calls.push(msg);
      if (msg.type === "chatassistant/camera_picture") {
        count += 1;
        return { filename: `cam_${count}.jpg`, url: `/api/chatassistant/snapshot/cam_${count}.jpg`, timestamp: count };
      }
      if (msg.type === "chatassistant/camera_picture_targets") {
        return { phones: [{ id: "notify.mobile_app_p1", name: "P1" }, { id: "notify.mobile_app_p2", name: "P2" }], chats: [] };
      }
      if (msg.type === "chatassistant/camera_picture_send") {
        return await new Promise((r) => { resolveSend = () => r({ results: [{ target: "notify.mobile_app_p1", status: "sent" }] }); });
      }
      return {};
    },
  };
  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast() {},
    caDialog: () => new Promise((r) => { resolveDialog = r; }),
    caSignedUrls: () => ({ get: async (_h, url) => url }),
    document: { createElement: () => makeEl("dialog") },
  };
  const { caBindCameraPicture } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPicture })`,
    context,
  );
  caBindCameraPicture(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getProfileId: () => "cam1",
    shadowRoot: { append() {} },
  });

  await btn.onclick(); // captures cam_1.jpg
  const viewPromise = viewBtn.onclick(); // opens cam_1.jpg in caDialog
  await new Promise((r) => setTimeout(r, 0));
  await btn.onclick(); // second capture produces cam_2.jpg while cam_1 dialog is open
  resolveDialog(true); // user clicks Senden in cam_1 dialog
  await viewPromise;
  await new Promise((r) => setTimeout(r, 0));

  box1.checked = true;
  box1.onchange();
  const sendPromise = submitBtn.onclick();
  assert.equal(submitBtn.disabled, true);
  // Changing another recipient during send must NOT re-enable the send button
  box2.checked = true;
  box2.onchange();
  assert.equal(submitBtn.disabled, true);
  resolveSend();
  await sendPromise;
  const sendCall = calls.find((c) => c.type === "chatassistant/camera_picture_send");
  assert.equal(sendCall.filename, "cam_1.jpg");
});

test("caBindCameraPicture locks direct send during capture and keeps shown thumbnail synchronized with profile", async () => {
  let resolveSecondCapture;
  let resolveTargets;
  const calls = [];
  const makeEl = (id = "") => ({
    id,
    hidden: true,
    disabled: false,
    src: "",
    innerHTML: "",
    checked: false,
    value: "",
    dataset: {},
    style: {},
    onclick: null,
    onchange: null,
    addEventListener() {},
    close() {},
    remove() {},
    showModal() {},
    querySelector(sel) {
      if (sel === ".modal-close") return makeEl("close");
      if (sel === "#sendPicCancel") return makeEl("cancel");
      if (sel === "#sendPicSubmit") return makeEl("submit");
      return makeEl(sel);
    },
    querySelectorAll() { return []; },
  });
  const btn = makeEl("cameraTakePicture");
  const box = makeEl("cameraPictureResult");
  const thumb = makeEl("cameraPictureThumb");
  const viewBtn = makeEl("cameraPictureView");
  const sendBtn = makeEl("cameraPictureSend");
  const rootMap = {
    "#cameraTakePicture": btn,
    "#cameraPictureResult": box,
    "#cameraPictureThumb": thumb,
    "#cameraPictureView": viewBtn,
    "#cameraPictureSend": sendBtn,
  };
  const root = { querySelector: (sel) => rootMap[sel] || null };
  let activeProfile = "cam1";
  let captureCount = 0;
  const hass = {
    async callWS(msg) {
      calls.push(msg);
      if (msg.type === "chatassistant/camera_picture") {
        captureCount += 1;
        if (captureCount === 1) {
          return { filename: "cam_shown.jpg", url: "/api/chatassistant/snapshot/cam_shown.jpg", timestamp: 1 };
        }
        return await new Promise((r) => { resolveSecondCapture = r; });
      }
      if (msg.type === "chatassistant/camera_picture_targets") {
        return await new Promise((r) => { resolveTargets = r; });
      }
      return {};
    },
  };
  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast() {},
    caDialog: async () => false,
    caSignedUrls: () => ({ get: async (_h, url) => url }),
    document: { createElement: () => makeEl("dialog") },
  };
  const { caBindCameraPicture } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPicture })`,
    context,
  );
  caBindCameraPicture(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getProfileId: () => activeProfile,
    shadowRoot: { append() {}, querySelector: () => null },
  });

  await btn.onclick();
  assert.equal(thumb.dataset.filename, "cam_shown.jpg");
  assert.equal(sendBtn.disabled, false);

  // While a second capture is in flight, direct send is disabled so it cannot race
  const secondCap = btn.onclick();
  assert.equal(sendBtn.disabled, true);
  assert.equal(viewBtn.disabled, true);
  await sendBtn.onclick();
  assert.equal(calls.filter((c) => c.type === "chatassistant/camera_picture_targets").length, 0);

  // Switching profile while capture 2 is in flight discards capture 2 result on arrival
  activeProfile = "cam2";
  resolveSecondCapture({ filename: "cam_other.jpg", url: "/api/chatassistant/snapshot/cam_other.jpg", timestamp: 2 });
  await secondCap;
  assert.equal(thumb.dataset.filename, "cam_shown.jpg");

  // Direct send also prevents starting a capture while target list is loading
  activeProfile = "cam1";
  const openPromise = sendBtn.onclick();
  assert.equal(btn.disabled, true);
  assert.equal(sendBtn.disabled, true);
  resolveTargets({ phones: [], chats: [] });
  await openPromise;
  assert.equal(btn.disabled, false);
  assert.equal(sendBtn.disabled, false);
});

test("chatassistant-dock enables pointer-events and modal styles for ca-send-pic-dialog", () => {
  assert.match(source, /\.ca-send-pic-dialog\s*\{[^}]*pointer-events:\s*auto/);
  assert.match(source, /\.ca-dialog-backdrop,\s*\.ca-toasts,\s*\.ca-send-pic-dialog\s*\{\s*pointer-events:\s*auto;\s*\}/);
});

test("caBindCameraPicture closes stale send dialog when a newer picture is shown and locks during view load", async () => {
  const calls = [];
  let openDialog = null;
  let resolveSigned;
  const makeEl = (id = "") => ({
    id,
    hidden: true,
    disabled: false,
    src: "",
    innerHTML: "",
    checked: false,
    value: "",
    dataset: {},
    style: {},
    closed: false,
    removed: false,
    onclick: null,
    onchange: null,
    addEventListener() {},
    close() { this.closed = true; if (openDialog === this) openDialog = null; },
    remove() { this.removed = true; if (openDialog === this) openDialog = null; },
    showModal() { openDialog = this; },
    querySelector(sel) {
      if (sel === ".modal-close") return makeEl("close");
      if (sel === "#sendPicCancel") return makeEl("cancel");
      if (sel === "#sendPicSubmit") return submitBtn;
      return makeEl(sel);
    },
    querySelectorAll(sel) {
      if (sel === 'input[type="checkbox"]') return checkboxes;
      if (sel === "[data-target-status]") return [];
      return [];
    },
  });
  const btn = makeEl("cameraTakePicture");
  const box = makeEl("cameraPictureResult");
  const thumb = makeEl("cameraPictureThumb");
  const viewBtn = makeEl("cameraPictureView");
  const sendBtn = makeEl("cameraPictureSend");
  const submitBtn = makeEl("sendPicSubmit");
  const p1 = Object.assign(makeEl(), { value: "notify.mobile_app_p1", checked: true });
  const checkboxes = [p1];
  const rootMap = {
    "#cameraTakePicture": btn,
    "#cameraPictureResult": box,
    "#cameraPictureThumb": thumb,
    "#cameraPictureView": viewBtn,
    "#cameraPictureSend": sendBtn,
  };
  const root = { querySelector: (sel) => rootMap[sel] || null };
  let capCount = 0;
  let signCount = 0;
  const hass = {
    async callWS(msg) {
      calls.push(msg);
      if (msg.type === "chatassistant/camera_picture") {
        capCount += 1;
        return { filename: `cam_${capCount}.jpg`, url: `/api/chatassistant/snapshot/cam_${capCount}.jpg`, timestamp: capCount };
      }
      if (msg.type === "chatassistant/camera_picture_targets") {
        return { phones: [{ id: "notify.mobile_app_p1", name: "P1" }], chats: [] };
      }
      return { results: [] };
    },
  };
  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast() {},
    caDialog: async () => false,
    caSignedUrls: () => ({
      get: async (_h, url) => {
        signCount += 1;
        if (signCount === 3) {
          return await new Promise((r) => { resolveSigned = () => r(`${url}?v=3`); });
        }
        return `${url}?v=${signCount}`;
      },
    }),
    document: { createElement: () => makeEl("dialog") },
  };
  const { caBindCameraPicture } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPicture })`,
    context,
  );
  caBindCameraPicture(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getProfileId: () => "cam1",
    shadowRoot: { append() {}, querySelector: (sel) => (sel === ".ca-send-pic-dialog" ? openDialog : null) },
  });

  // Capture 1 -> open direct send dialog -> take Capture 2 -> dialog 1 must close and refuse stale send
  await btn.onclick();
  await sendBtn.onclick();
  const dialog1 = openDialog;
  assert.ok(dialog1);
  await btn.onclick();
  assert.equal(thumb.dataset.filename, "cam_2.jpg");
  assert.equal(dialog1.closed, true);
  assert.equal(dialog1.removed, true);
  await submitBtn.onclick();
  assert.equal(calls.filter((c) => c.type === "chatassistant/camera_picture_send").length, 0);

  // Clicking viewBtn locks btn while signed preview URL is loading
  const viewLoad = viewBtn.onclick();
  assert.equal(btn.disabled, true);
  await btn.onclick();
  assert.equal(calls.filter((c) => c.type === "chatassistant/camera_picture").length, 2);
  resolveSigned();
  await viewLoad;
  assert.equal(btn.disabled, false);
});

test("old backend without can_picture keeps take-picture button and hides toggles", () => {
  const htmlSrc = section("_cameraTabHtml(camera) {", "_setHomeContent(container, html) {");
  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caCameraStatusHtml: () => "",
    caCameraTalkHtml: () => "",
    caCameraActionsHtml: (opts) => opts,
    safeGetStorage: () => "",
  };
  const fn = vm.runInNewContext(`({ ${htmlSrc} })._cameraTabHtml`, context);
  const self = {
    _hass: { user: { is_admin: true } },
    _rt: { dock: {}, canPicture: true },
    _cameraHistoryKey: () => "k",
  };
  const out = fn.call(self, { id: "cam1", name: "Cam", kind: "camera" });
  assert.match(out, /ca-camera-view/);
  // Verify exact flags passed to caCameraActionsHtml
  let captured = null;
  context.caCameraActionsHtml = (opts) => { captured = opts; return ""; };
  fn.call(self, { id: "cam1", name: "Cam", kind: "camera" });
  assert.equal(captured.picture, true, "old backend keeps take-picture button");
  assert.equal(captured.canTogglePictures, false, "old backend hides toggles");
});

test("CA_CAMERA_CSS keeps sections with visible ha-switch visible", () => {
  assert.match(
    source,
    /\.ca-camera-actions section:not\(:has\(button:not\(\[hidden\]\), ha-switch:not\(\[hidden\]\)\)\)/,
  );
  assert.match(
    source,
    /\.ca-camera-actions:not\(:has\(button:not\(\[hidden\]\), ha-switch:not\(\[hidden\]\)\)\)/,
  );
});

test("syncDoorbellPicture hides and re-enables button on an open ring window", () => {
  const sectionEl = { hidden: false };
  const btn = { hidden: false, closest: (sel) => (sel === "section" ? sectionEl : null) };
  const box = { hidden: false };
  let closed = false;
  const dlg = { close: () => { closed = true; } };
  const syncSrc = section("syncDoorbellPicture(cameras) {", "_renderDoorbellTabs() {");
  const fn = vm.runInNewContext(`({ ${syncSrc} }).syncDoorbellPicture`, {});
  const dock = {
    _doorbell: { profile_id: "bell1", can_picture: true, take_pictures: true },
    _rt: { state: { _hass: { user: { is_admin: true } } } },
    shadowRoot: {
      getElementById: (id) => (id === "cameraTakePicture" ? btn : id === "cameraPictureResult" ? box : null),
      querySelector: (sel) => (sel === ".ca-send-pic-dialog" ? dlg : null),
    },
  };
  fn.call(dock, [{ id: "bell1", take_pictures: false }]);
  assert.equal(dock._doorbell.take_pictures, false);
  assert.equal(btn.hidden, true);
  assert.equal(sectionEl.hidden, true);
  assert.equal(box.hidden, true);
  assert.equal(closed, true);

  fn.call(dock, [{ id: "bell1", take_pictures: true }]);
  assert.equal(dock._doorbell.take_pictures, true);
  assert.equal(btn.hidden, false);
  assert.equal(sectionEl.hidden, false);

  // Absent can_picture capability must keep capture hidden even if take_pictures is true
  dock._doorbell = { profile_id: "bell1", take_pictures: true };
  fn.call(dock, [{ id: "bell1", take_pictures: true }]);
  assert.equal(btn.hidden, true);
  assert.equal(sectionEl.hidden, true);
  assert.equal(box.hidden, true);
});

test("caBindCameraPicture unlocks buttons after aborted capture or failed preview URL", async () => {
  const makeEl = (id = "") => ({
    id,
    hidden: true,
    disabled: false,
    src: "",
    innerHTML: "",
    dataset: {},
    style: {},
    onclick: null,
  });
  const btn = makeEl("cameraTakePicture");
  const box = makeEl("cameraPictureResult");
  const thumb = makeEl("cameraPictureThumb");
  const viewBtn = makeEl("cameraPictureView");
  const sendBtn = makeEl("cameraPictureSend");
  const rootMap = {
    "#cameraTakePicture": btn,
    "#cameraPictureResult": box,
    "#cameraPictureThumb": thumb,
    "#cameraPictureView": viewBtn,
    "#cameraPictureSend": sendBtn,
  };
  const root = { querySelector: (sel) => rootMap[sel] || null };
  let mode = "abort";
  const toasts = [];
  const hass = {
    async callWS() {
      if (mode === "abort") {
        const err = new Error("unloaded");
        err.code = "unloaded";
        throw err;
      }
      return { filename: "cam_ok.jpg", url: "/api/chatassistant/snapshot/cam_ok.jpg", timestamp: 1 };
    },
  };
  const context = {
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast: (_root, msg) => toasts.push(msg),
    caDialog: async () => false,
    caSignedUrls: () => ({
      get: async (_h, url) => {
        if (mode === "view_fail") throw new Error("network");
        return `${url}?sig=1`;
      },
    }),
    document: { createElement: () => makeEl("dialog") },
  };
  const { caBindCameraPicture } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPicture })`,
    context,
  );
  caBindCameraPicture(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getProfileId: () => "cam1",
    shadowRoot: { append() {}, querySelector: () => null, querySelectorAll: () => [] },
  });

  await btn.onclick();
  assert.equal(btn.disabled, false);
  assert.equal(viewBtn.disabled, true);
  assert.equal(sendBtn.disabled, true);
  assert.equal(toasts.length, 1);

  mode = "ok";
  await btn.onclick();
  assert.equal(btn.disabled, false);
  assert.equal(viewBtn.disabled, false);
  assert.equal(sendBtn.disabled, false);

  mode = "view_fail";
  await viewBtn.onclick();
  assert.equal(btn.disabled, false);
  assert.equal(viewBtn.disabled, false);
  assert.equal(sendBtn.disabled, false);
  assert.equal(toasts.length, 2);
});

test("caOpenPicturesDialog snapshots delete set, ignores stale filter responses, caches thumbs, guards failed download, and formats retention_days=0", async () => {
  const wsCalls = [];
  const toasts = [];
  let resolveFirst;
  let signedCalls = 0;
  let confirmResolve;
  const createdTiles = [];

  const makeEl = (id = "", tag = "div") => {
    const el = {
      id,
      tag,
      hidden: false,
      disabled: false,
      checked: false,
      value: "",
      src: "",
      textContent: "",
      innerHTML: "",
      dataset: {},
      style: {},
      children: [],
      onclick: null,
      onchange: null,
      addEventListener() {},
      close() {},
      remove() {},
      showModal() {},
      append(...nodes) { this.children.push(...nodes); },
      querySelector(sel) {
        if (sel === "img") return this._img || (this._img = makeEl("img", "img"));
        if (sel === 'input[type="checkbox"]') return this._cb || (this._cb = makeEl("cb", "input"));
        if (map[sel]) return map[sel];
        return makeEl(sel);
      },
      querySelectorAll(sel) {
        if (sel === ".ca-pic-tile") return createdTiles;
        return [];
      },
    };
    return el;
  };

  const statsEl = makeEl("picsStats");
  const camSel = makeEl("picsFilterCam", "select");
  const kindSel = makeEl("picsFilterKind", "select");
  const selectBtn = makeEl("picsSelectBtn", "button");
  const delSelBtn = makeEl("picsDeleteSelBtn", "button");
  const gridEl = makeEl("picsGrid");
  const moreBtn = makeEl("picsMoreBtn", "button");
  const map = {
    "#picsStats": statsEl,
    "#picsFilterCam": camSel,
    "#picsFilterKind": kindSel,
    "#picsSelectBtn": selectBtn,
    "#picsDeleteSelBtn": delSelBtn,
    "#picsGrid": gridEl,
    "#picsMoreBtn": moreBtn,
  };
  let dlgEl;
  const origAppend = gridEl.append;
  gridEl.append = (sec) => {
    origAppend.call(gridEl, sec);
    sec.children.forEach((grid) => {
      if (grid.children) grid.children.forEach((tile) => createdTiles.push(tile));
    });
  };

  const hass = {
    async callWS(msg) {
      wsCalls.push(msg);
      if (msg.type === "chatassistant/camera_pictures") {
        if (msg.kind === "ring") {
          return await new Promise((r) => { resolveFirst = () => r({ items: [{ filename: "cam_stale.jpg", url: "/s/stale", thumb_url: "/s/stale?thumb=1", profile_id: "c1", camera_name: "C1", kind: "ring", timestamp: 1, kept: false, size_bytes: 100 }], stats: { total_count: 1, total_bytes: 100, kept_count: 0, keep_max: 50, retention_days: 0 }, cameras: [{ id: "c1", name: "C1" }], has_more: false }); });
        }
        return {
          items: [
            { filename: "cam_1.jpg", url: "/s/1", thumb_url: "/s/1?thumb=1", profile_id: "c1", camera_name: "C1", kind: "manual", timestamp: 10, kept: false, size_bytes: 2048 },
            { filename: "cam_2.jpg", url: "/s/2", thumb_url: "/s/2?thumb=1", profile_id: "c1", camera_name: "C1", kind: "manual", timestamp: 20, kept: false, size_bytes: 2048 },
          ],
          stats: { total_count: 2, total_bytes: 4096, kept_count: 0, keep_max: 50, retention_days: 0 },
          cameras: [{ id: "c1", name: "C1" }],
          has_more: false,
        };
      }
      return { deleted: msg.filenames, count: msg.filenames?.length || 0 };
    },
  };

  let clickedDownload = false;
  const context = {
    caT: (t, ...args) => args.reduce((s, v, i) => s.replace(`{${i}}`, String(v)), t),
    caEscape: (t) => String(t),
    caToast: (_r, msg) => toasts.push(msg),
    caDialog: () => new Promise((r) => { confirmResolve = r; }),
    caSignedUrls: () => ({ get: async (_h, url) => { signedCalls += 1; return `${url}&sig=1`; } }),
    fetch: async () => ({ ok: false, status: 404, blob: async () => { throw new Error("should not read blob"); } }),
    URL: { createObjectURL: () => { clickedDownload = true; return "blob:x"; }, revokeObjectURL() {} },
    document: {
      createElement: (tag) => {
        if (tag === "dialog") {
          dlgEl = makeEl("dialog", "dialog");
          return dlgEl;
        }
        if (tag === "a") return Object.assign(makeEl("a", "a"), { click() { clickedDownload = true; } });
        return makeEl("", tag);
      },
    },
  };

  const fn = vm.runInNewContext(
    `${section("function caFormatBytes(", "function caBindCameraSpeech(")}\n({ caOpenPicturesDialog })`,
    context,
  ).caOpenPicturesDialog;

  await fn({ hass, shadowRoot: { append() {} }, stationId: "st1" });
  assert.match(statsEl.textContent, /Keine zeitliche Löschung/);
  assert.equal(statsEl.textContent.includes("0 Tagen"), false);

  // Stale filter response must not overwrite newer result
  kindSel.value = "ring";
  const staleReq = kindSel.onchange();
  kindSel.value = "manual";
  await kindSel.onchange();
  resolveFirst();
  await staleReq;
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(createdTiles.some((t) => t.dataset.filename === "cam_1.jpg"));
  assert.equal(createdTiles.some((t) => t.dataset.filename === "cam_stale.jpg"), false);

  // Selection toggles update checkbox in place without re-signing thumbnails
  const signedBefore = signedCalls;
  selectBtn.onclick();
  createdTiles[createdTiles.length - 2].onclick();
  assert.equal(signedCalls, signedBefore, "selection click must not reload thumbnails");

  // Delete snapshots selection before confirm dialog resolves
  const delPromise = delSelBtn.onclick();
  createdTiles[createdTiles.length - 1].onclick(); // change selection after confirm opened
  confirmResolve(true);
  await delPromise;
  const delMsg = wsCalls.find((c) => c.type === "chatassistant/camera_pictures_delete");
  assert.deepEqual([...delMsg.filenames], ["cam_1.jpg"]);
  assert.equal(clickedDownload, false);
});

test("caBindCameraPicture does not promote second image until decode succeeds", async () => {
  const makeEl = (id = "") => ({
    id,
    hidden: true,
    disabled: false,
    src: "",
    innerHTML: "",
    dataset: {},
    style: {},
    onclick: null,
  });
  const btn = makeEl("cameraTakePicture");
  const box = makeEl("cameraPictureResult");
  const thumb = makeEl("cameraPictureThumb");
  const viewBtn = makeEl("cameraPictureView");
  const sendBtn = makeEl("cameraPictureSend");
  const rootMap = {
    "#cameraTakePicture": btn,
    "#cameraPictureResult": box,
    "#cameraPictureThumb": thumb,
    "#cameraPictureView": viewBtn,
    "#cameraPictureSend": sendBtn,
  };
  const root = { querySelector: (sel) => rootMap[sel] || null };
  let count = 0;
  let rejectDecode;
  const toasts = [];
  class FakeImage {
    set src(url) {
      this._src = url;
    }
    decode() {
      if (this._src.includes("cam_2")) {
        return new Promise((_res, rej) => { rejectDecode = rej; });
      }
      return Promise.resolve();
    }
  }
  const hass = {
    async callWS() {
      count += 1;
      return { filename: `cam_${count}.jpg`, url: `/api/chatassistant/snapshot/cam_${count}.jpg`, timestamp: count };
    },
  };
  const context = {
    Image: FakeImage,
    caT: (t) => t,
    caEscape: (t) => String(t),
    caToast: (_r, msg) => toasts.push(msg),
    caDialog: async () => false,
    caSignedUrls: () => ({ get: async (_h, url) => `${url}?sig=1` }),
    document: { createElement: () => makeEl("dialog") },
  };
  const { caBindCameraPicture } = vm.runInNewContext(
    `${section("async function caOpenSendPictureDialog(", "function caBindCameraSpeech(")}\n({ caBindCameraPicture })`,
    context,
  );
  caBindCameraPicture(root, {
    getHass: () => hass,
    getStationId: () => "st1",
    getProfileId: () => "cam1",
    shadowRoot: { append() {}, querySelector: () => null, querySelectorAll: () => [] },
  });

  await btn.onclick();
  assert.equal(thumb.dataset.filename, "cam_1.jpg");
  const second = btn.onclick();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(thumb.dataset.filename, "cam_1.jpg", "cam_2 must not replace preview before decode");
  rejectDecode(new Error("decode failed"));
  await second;
  assert.equal(thumb.dataset.filename, "cam_1.jpg");
  assert.equal(thumb.src, "/api/chatassistant/snapshot/cam_1.jpg?sig=1");
  assert.equal(toasts.length, 1);
  assert.equal(btn.disabled, false);
});
