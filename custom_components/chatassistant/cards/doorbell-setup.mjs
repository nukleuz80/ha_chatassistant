/**
 * Set up a doorbell in four steps (administrators only).
 *
 * Loaded by the card only when needed. Names from Home Assistant are set as
 * text, never as HTML. The test rings without saving anything.
 */

export const TEXTS = {
  de: {
    title: 'Türklingel einrichten', step: '{0} von 4', steps: ['Kamera', 'Klingel', 'Türöffner', 'Test'], optional: 'optional',
    back: 'Zurück', next: 'Weiter', cancel: 'Abbrechen', close: 'Schließen', save: 'Fertig', loading: 'Wird geladen …',
    loadFailed: 'Die Kameras konnten nicht geladen werden.', noCameras: 'Home Assistant hat noch keine Kamera. Richte zuerst eine ein.',
    cameraAsk: 'Welche Kamera zeigt die Tür?', cameraHint: 'Kameras mit Klingeltaste stehen oben.',
    found: 'Klingeltaste gefunden', notFound: 'Ohne eigene Klingeltaste',
    ringAsk: 'Womit wird geklingelt?', ringHint: 'Passendes ist schon ausgewählt.',
    own: 'Klingeltaste dieser Kamera, automatisch gefunden',
    other: 'Anderer Knopf', otherHint: 'Funktaster, Sensor oder Taste aus Home Assistant',
    cardOnly: 'Nur Knopf in der Karte', cardOnlyHint: 'Wenn es an der Tür keine Taste gibt',
    kind: 'Klingelt bei', anyKind: 'Jeder Ereignisart', kindHint: 'Diese Taste meldet mehrere Ereignisarten. Wähle die, bei der es klingeln soll.',
    remotes: 'Fernbedienungen ohne eigene Entität klingeln über eine Automation, die eine Helfer-Taste drückt.',
    openAsk: 'Soll sich die Tür öffnen lassen?', openHint: 'Das kannst du auch später in den Integrationsoptionen festlegen.',
    lock: 'Schloss aus Home Assistant', script: 'Skript', scriptHint: 'Zum Beispiel für einen Türsummer',
    noOpener: 'Kein Türöffner', noOpenerHint: 'Nur sehen',
    pull: 'Tür aufziehen statt nur aufschließen',
    safe: 'Vor dem Öffnen fragt die Karte immer nach. Öffnen darf nur, wer das Schloss oder Skript auch in Home Assistant bedienen darf. Ein Schloss geht nie über die Push-Nachricht auf. Der Türassistent öffnet nie.',
    testAsk: 'Ausprobieren', testHint: 'Beim Test klingeln alle ausgewählten Geräte.',
    name: 'Name', stations: 'Klingelt auf', all: 'Allen Geräten', chosen: 'Ausgewählten Geräten',
    cardButton: 'Knopf „Klingeln“ in der Karte',
    cardButtonHint: 'Klingeln kann jeder angemeldete Benutzer, der die Kamera sehen darf. In der Kameraansicht gibt es dann keinen Türöffner.',
    outside: 'Hängt das Tablet draußen, gib ihm ein eigenes Benutzerkonto, das weder Schloss noch Skript bedienen darf.',
    test: 'Testklingeln', testing: 'Klingelt …', tested: 'Auf {0} Geräten angezeigt', testedOne: 'Auf 1 Gerät angezeigt',
    testedNone: 'Kein ausgewähltes Gerät ist gerade mit ChatAssistant verbunden.',
    failed: 'Das hat nicht geklappt.', reload: 'Beim Speichern lädt ChatAssistant kurz neu, laufende Gespräche enden.',
    search: 'Suchen', choose: 'Bitte auswählen', saved: 'Türklingel gespeichert.',
  },
  en: {
    title: 'Set up doorbell', step: '{0} of 4', steps: ['Camera', 'Bell', 'Door opener', 'Test'], optional: 'optional',
    back: 'Back', next: 'Next', cancel: 'Cancel', close: 'Close', save: 'Done', loading: 'Loading …',
    loadFailed: 'The cameras could not be loaded.', noCameras: 'Home Assistant has no camera yet. Set one up first.',
    cameraAsk: 'Which camera shows the door?', cameraHint: 'Cameras with a doorbell button are at the top.',
    found: 'Doorbell button found', notFound: 'No doorbell button of its own',
    ringAsk: 'What rings the bell?', ringHint: 'The best match is already selected.',
    own: 'Doorbell button of this camera, found automatically',
    other: 'Another button', otherHint: 'Wireless button, sensor or button from Home Assistant',
    cardOnly: 'Only a button in the card', cardOnlyHint: 'If there is no button at the door',
    kind: 'Rings on', anyKind: 'Every kind of event', kindHint: 'This button reports several kinds of events. Choose the one that should ring.',
    remotes: 'Remotes without an entity of their own ring through an automation that presses a helper button.',
    openAsk: 'Should the door be opened from here?', openHint: 'You can also set this later in the integration options.',
    lock: 'Lock from Home Assistant', script: 'Script', scriptHint: 'For example for a door buzzer',
    noOpener: 'No door opener', noOpenerHint: 'Only watch',
    pull: 'Pull the door open instead of only unlocking',
    safe: 'The card always asks before opening. Only people who may control the lock or script in Home Assistant can open. A lock never opens from the push notification. The door assistant never opens.',
    testAsk: 'Try it', testHint: 'The test rings on all selected devices.',
    name: 'Name', stations: 'Rings on', all: 'All devices', chosen: 'Selected devices',
    cardButton: '“Ring” button in the card',
    cardButtonHint: 'Every signed-in user who may see the camera can ring. The camera view then shows no door opener.',
    outside: 'If the tablet hangs outside, give it its own user account that may control neither lock nor script.',
    test: 'Test ring', testing: 'Ringing …', tested: 'Shown on {0} devices', testedOne: 'Shown on 1 device',
    testedNone: 'No selected device is connected to ChatAssistant right now.',
    failed: 'That did not work.', reload: 'Saving briefly reloads ChatAssistant, running calls end.',
    search: 'Search', choose: 'Please choose', saved: 'Doorbell saved.',
  },
};

const STYLE = `
  :host { all: initial; color-scheme: inherit; font-family: var(--ha-font-family-body, Roboto, "Noto Sans", sans-serif); font-size: 16px; line-height: 1.4; }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  dialog {
    --line: color-mix(in srgb, var(--primary-text-color, #212121) 18%, transparent);
    --soft: color-mix(in srgb, var(--primary-text-color, #212121) 6%, transparent);
    --accent: var(--primary-color, #03a9f4);
    --fill: color-mix(in srgb, var(--accent) 70%, #000);
    width: min(860px, calc(100vw - 32px)); height: min(660px, calc(100dvh - 32px)); max-width: none; max-height: none; padding: 0;
    border: 1px solid var(--line); border-radius: 18px; overflow: hidden;
    background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121);
  }
  dialog[open] { display: grid; grid-template: auto minmax(0, 1fr) auto / 220px minmax(0, 1fr); }
  dialog::backdrop { background: rgba(0, 0, 0, .5); }
  header { grid-column: 1 / -1; display: flex; align-items: center; gap: 10px; padding: 14px 20px; border-bottom: 1px solid var(--line); }
  h2 { flex: 1; margin: 0; font-size: 1.15rem; font-weight: 500; }
  header span, small, .hint { color: var(--secondary-text-color, #5f6368); font-size: .85rem; line-height: 1.4; }
  .steps { grid-row: 2 / 4; margin: 0; padding: 14px 12px; list-style: none; border-right: 1px solid var(--line); }
  .steps li { display: flex; align-items: center; gap: 12px; min-height: 52px; padding: 8px 10px; border-radius: 8px; }
  .steps li[aria-current] { background: color-mix(in srgb, var(--accent) 14%, transparent); font-weight: 600; }
  .steps i { flex: none; display: grid; place-items: center; width: 26px; height: 26px; border: 2px solid var(--line); border-radius: 50%; font-style: normal; font-size: .8rem; }
  .steps .done i { border-color: var(--fill); background: var(--fill); color: #fff; }
  .steps small { display: block; font-weight: 400; overflow-wrap: anywhere; }
  main { min-width: 0; overflow-y: auto; padding: 18px 20px; }
  h3 { margin: 0 0 4px; font-size: 1.15rem; }
  main > * + * { margin-top: 10px; }
  .options { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 270px), 1fr)); gap: 10px; }
  .option {
    display: flex; align-items: center; gap: 12px; min-height: 60px; padding: 8px 12px; cursor: pointer;
    border: 1px solid var(--line); border-radius: 12px; background: var(--soft);
  }
  .option:has(input:checked) { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
  .option span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .option b { display: block; font-weight: 600; }
  .option small { display: block; }
  .option img { flex: none; width: 64px; height: 44px; object-fit: cover; border-radius: 8px; background: #000; }
  input[type=radio], input[type=checkbox] { flex: none; width: 20px; height: 20px; margin: 0; accent-color: var(--accent); }
  .picker { display: grid; gap: 8px; }
  label.field { display: grid; gap: 4px; }
  input:not([type=radio], [type=checkbox]), select {
    width: 100%; min-height: 44px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px;
    background: var(--card-background-color, #fff); color: inherit; font: inherit;
  }
  .note { padding: 10px 12px; border-radius: 12px; background: var(--soft); }
  button {
    min-height: 44px; padding: 8px 18px; border: 1px solid var(--line); border-radius: 8px; cursor: pointer;
    background: var(--card-background-color, #fff); color: inherit; font: inherit; font-size: .9rem; font-weight: 600;
  }
  button.main { margin-left: auto; border-color: transparent; background: var(--fill); color: #fff; }
  button.wide { width: 100%; }
  button:disabled { opacity: .55; cursor: default; }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .status:empty { display: none; }
  .error { color: var(--error-color, #db4437); }
  footer { display: flex; gap: 8px; padding: 12px 20px; border-top: 1px solid var(--line); }
  @media (max-width: 700px) {
    dialog { width: 100vw; height: 100dvh; margin: 0; border: 0; border-radius: 0; }
    dialog[open] { grid-template: auto auto minmax(0, 1fr) auto / minmax(0, 1fr); }
    header { border: 0; padding: 12px 16px; }
    .steps { grid-row: auto; display: flex; gap: 4px; padding: 0 16px 4px; border: 0; }
    .steps li { flex: 1; min-height: 4px; height: 4px; padding: 0; border-radius: 4px; background: var(--line); }
    .steps li.done, .steps li[aria-current] { background: var(--accent); }
    .steps li > * { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
    main { padding: 14px 16px; }
    footer { padding: 12px 16px calc(12px + env(safe-area-inset-bottom)); }
  }
`;

const OTHER = 'other';
const CARD = 'card';
const SCRIPT = 'script';

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null) continue;
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

/** What the answers mean for the server; null while something is missing. */
export function payload(state) {
  const trigger = state.ring === OTHER ? state.otherTrigger : state.ring === CARD ? '' : state.ring;
  const opener = state.opener === SCRIPT ? state.script : state.opener;
  const name = state.name.trim();
  if (!state.camera || !name) return null;
  if (state.ring === OTHER && !trigger) return null;
  if (state.opener === SCRIPT && !opener) return null;
  if (!state.all && !state.stations.length) return null;
  return {
    name, camera_entity: state.camera, trigger_entity: trigger,
    ...(trigger.startsWith('event.') && { event_type: state.eventType }),
    card_button: state.ring === CARD || state.cardButton,
    opener, lock_action: opener.startsWith('lock.') && state.pull ? 'open' : 'unlock',
    stations: state.all ? [] : state.stations,
  };
}

/** Whether "Next" may leave this step. */
export function complete(state, step) {
  if (step === 0) return Boolean(state.camera);
  if (step === 1) return state.ring !== OTHER || Boolean(state.otherTrigger);
  if (step === 2) return state.opener !== SCRIPT || Boolean(state.script);
  return payload(state) !== null;
}

/** env: hass(), german, toast(text) */
export async function openSetup({ hass, german, toast }) {
  const t = TEXTS[german ? 'de' : 'en'];
  const fill = (text, value) => text.replace('{0}', value);
  const call = (type, data = {}) => hass().callWS({ type: `chatassistant/doorbell_setup/${type}`, ...data });
  const host = document.createElement('div');
  const counter = el('span');
  const steps = el('ol', { className: 'steps' });
  const main = el('main');
  const footer = el('footer');
  const dialog = el('dialog', { 'aria-label': t.title }, el('header', {}, el('h2', { textContent: t.title }), counter), steps, main, footer);
  host.attachShadow({ mode: 'open' }).append(el('style', { textContent: STYLE }), dialog);
  document.body.append(host);
  dialog.onclose = () => host.remove();
  const button = (text, onclick, className = '') => el('button', { type: 'button', textContent: text, onclick, className });
  main.append(el('p', { textContent: t.loading, role: 'status' }));
  footer.append(button(t.cancel, () => dialog.close()));
  dialog.showModal();

  let options;
  try {
    options = await call('options');
  } catch {
    main.replaceChildren(el('p', { className: 'error', role: 'alert', textContent: t.loadFailed }));
    return;
  }
  if (!options.cameras.length) {
    main.replaceChildren(el('p', { textContent: t.noCameras }));
    return;
  }

  const state = {
    camera: '', ring: CARD, otherTrigger: '', eventType: '', opener: '', script: '', pull: false,
    name: '', all: true, stations: [], cardButton: false,
  };
  const nameOf = (list, id) => list.find((item) => item.entity_id === id)?.name || id;
  const triggerOf = (id) => options.triggers.find((item) => item.entity_id === id);
  const suggestKind = (id) => { state.eventType = triggerOf(id)?.event_type || ''; };
  const pickCamera = (camera) => {
    Object.assign(state, { camera: camera.entity_id, ring: camera.trigger || OTHER, otherTrigger: '', name: camera.name });
    suggestKind(camera.trigger);
  };
  pickCamera(options.cameras[0]);
  let step = 0;
  let busy = false;
  let next;
  const check = () => { next.disabled = busy || !complete(state, step); };

  const option = (group, checked, title, detail, onpick, picture) => el('label', { className: 'option' },
    picture ? el('img', { src: picture, alt: '', loading: 'lazy', onerror() { this.remove(); } }) : null,
    el('span', {}, el('b', { textContent: title }), detail ? el('small', { textContent: detail }) : null),
    el('input', { type: 'radio', name: group, checked, onchange: onpick }));

  const toggle = (checked, title, detail, onpick, disabled = false) => el('label', { className: 'option' },
    el('span', {}, el('b', { textContent: title }), detail ? el('small', { textContent: detail }) : null),
    el('input', { type: 'checkbox', checked, disabled, onchange() { onpick(this.checked); check(); } }));

  // Homes have hundreds of sensors, so the list can be narrowed down.
  const picker = (list, value, onpick) => {
    const select = el('select', { 'aria-label': t.choose });
    const draw = (term) => {
      const words = term.trim().toLocaleLowerCase().split(/\s+/);
      const hits = list.filter((item) => item.entity_id === select.value
        || words.every((word) => `${item.name} ${item.entity_id}`.toLocaleLowerCase().includes(word)));
      const current = select.value || value;
      select.replaceChildren(el('option', { value: '', textContent: t.choose }),
        ...hits.map((item) => el('option', { value: item.entity_id, textContent: `${item.name} (${item.entity_id})` })));
      select.value = hits.some((item) => item.entity_id === current) ? current : '';
    };
    draw('');
    select.onchange = () => { onpick(select.value); check(); };
    const search = el('input', { type: 'search', placeholder: t.search, 'aria-label': t.search });
    search.oninput = () => {
      draw(search.value);
      onpick(select.value);
      check();
    };
    return el('div', { className: 'picker' }, list.length > 12 ? search : null, select);
  };
  const heading = (title, hint) => [el('h3', { textContent: title, tabIndex: -1 }), el('p', { className: 'hint', textContent: hint })];

  const views = [
    () => [...heading(t.cameraAsk, t.cameraHint), el('div', { className: 'options', role: 'radiogroup', 'aria-label': t.cameraAsk },
      options.cameras.map((camera) => option('camera', state.camera === camera.entity_id, camera.name,
        camera.trigger ? t.found : t.notFound, () => { pickCamera(camera); drawSteps(); check(); },
        hass().states?.[camera.entity_id]?.attributes?.entity_picture)))],

    () => {
      const camera = options.cameras.find((item) => item.entity_id === state.camera);
      const trigger = () => (state.ring === OTHER ? state.otherTrigger : state.ring);
      const pick = (value) => () => { state.ring = value; suggestKind(trigger()); draw(value); };
      const kinds = el('div');
      const drawKinds = () => {
        const { entity_id: id, event_types: types = [] } = triggerOf(trigger()) || {};
        const label = (type) => hass().formatEntityAttributeValue?.(hass().states?.[id], 'event_type', type) || type;
        kinds.hidden = types.length < 2;
        kinds.replaceChildren(...(kinds.hidden ? [] : [el('label', { className: 'field' }, el('small', { textContent: t.kind }),
          el('select', { onchange() { state.eventType = this.value; } },
            types.map((type) => el('option', { value: type, textContent: label(type), selected: type === state.eventType })),
            el('option', { value: '', textContent: t.anyKind, selected: !state.eventType }))),
        el('p', { className: 'hint', textContent: t.kindHint })]));
      };
      drawKinds();
      return [...heading(t.ringAsk, camera.trigger ? t.ringHint : ''), el('div', { className: 'options', role: 'radiogroup', 'aria-label': t.ringAsk },
        camera.trigger ? option('ring', state.ring === camera.trigger, nameOf(options.triggers, camera.trigger), t.own, pick(camera.trigger)) : null,
        option('ring', state.ring === OTHER, t.other, t.otherHint, pick(OTHER)),
        option('ring', state.ring === CARD, t.cardOnly, t.cardOnlyHint, pick(CARD))),
      state.ring === OTHER ? picker(options.triggers, state.otherTrigger, (value) => {
        if (value === state.otherTrigger) return;
        state.otherTrigger = value;
        suggestKind(value);
        drawKinds();
      }) : null,
      kinds, el('p', { className: 'note hint', textContent: t.remotes })];
    },

    () => {
      const pick = (value) => () => { state.opener = value; state.pull = false; draw(value); };
      const lock = options.locks.find((item) => item.entity_id === state.opener);
      return [...heading(t.openAsk, t.openHint), el('div', { className: 'options', role: 'radiogroup', 'aria-label': t.openAsk },
        options.locks.map((item) => option('opener', state.opener === item.entity_id, item.name, t.lock, pick(item.entity_id))),
        options.scripts.length ? option('opener', state.opener === SCRIPT, t.script, t.scriptHint, pick(SCRIPT)) : null,
        option('opener', state.opener === '', t.noOpener, t.noOpenerHint, pick(''))),
      state.opener === SCRIPT ? picker(options.scripts, state.script, (value) => { state.script = value; }) : null,
      lock?.can_open ? toggle(state.pull, t.pull, '', (value) => { state.pull = value; }) : null,
      el('p', { className: 'note hint', textContent: t.safe })];
    },

    () => {
      const result = el('p', { className: 'status', role: 'status' });
      const test = button(t.test, async () => {
        const data = payload(state);
        if (!data || busy) return;
        test.disabled = true;
        result.className = 'status';
        result.textContent = t.testing;
        try {
          const { stations } = await call('test', data);
          result.textContent = !stations ? t.testedNone : stations === 1 ? t.testedOne : fill(t.tested, stations);
        } catch {
          result.className = 'status error';
          result.textContent = t.failed;
        }
        test.disabled = false;
      }, 'wide');
      const cardOnly = state.ring === CARD;
      const chosen = el('div', { className: 'options', hidden: state.all }, options.stations.map((station) => toggle(
        state.stations.includes(station.station_id), station.name, '', (on) => {
          state.stations = on ? [...state.stations, station.station_id] : state.stations.filter((id) => id !== station.station_id);
        })));
      return [...heading(t.testAsk, t.testHint),
        el('label', { className: 'field' }, el('small', { textContent: t.name }),
          el('input', { type: 'text', maxLength: 120, value: state.name, oninput() { state.name = this.value; check(); } })),
        el('label', { className: 'field' }, el('small', { textContent: t.stations }),
          el('select', { onchange() { state.all = this.value === 'all'; chosen.hidden = state.all; check(); } },
            el('option', { value: 'all', textContent: t.all, selected: state.all }),
            el('option', { value: 'chosen', textContent: t.chosen, selected: !state.all }))),
        chosen,
        toggle(cardOnly || state.cardButton, t.cardButton, t.cardButtonHint, (on) => { state.cardButton = on; draw('toggle'); }, cardOnly),
        cardOnly || state.cardButton ? el('p', { className: 'note hint', textContent: t.outside }) : null,
        test, result, el('p', { className: 'hint', textContent: t.reload })];
    },
  ];

  const save = async () => {
    busy = true;
    check();
    try {
      await call('save', payload(state));
      dialog.close();
      toast(t.saved);
    } catch {
      busy = false;
      check();
      main.querySelector('.save-error')?.remove();
      main.append(el('p', { className: 'error save-error', role: 'alert', textContent: t.failed }));
      main.lastElementChild.scrollIntoView({ block: 'nearest' });
    }
  };

  const answers = () => [
    nameOf(options.cameras, state.camera),
    state.ring === CARD ? t.cardOnly : nameOf(options.triggers, state.ring === OTHER ? state.otherTrigger : state.ring),
    state.opener === '' ? t.noOpener : state.opener === SCRIPT ? nameOf(options.scripts, state.script) : nameOf(options.locks, state.opener),
  ];
  function drawSteps() {
    const given = answers();
    counter.textContent = fill(t.step, step + 1);
    steps.replaceChildren(...t.steps.map((text, index) => el('li', {
      className: index < step ? 'done' : '', 'aria-current': index === step ? 'step' : undefined,
    }, el('i', { textContent: index < step ? '✓' : index + 1 }),
    el('span', { textContent: text }, el('small', { textContent: index < step ? given[index] : index === 2 ? t.optional : '' })))));
  }
  /** focus: value of the option that was just chosen, so the keyboard stays there. */
  function draw(focus) {
    drawSteps();
    main.replaceChildren(...views[step]().filter(Boolean));
    next = button(step === 3 ? t.save : t.next, () => {
      if (step === 3) void save();
      else { step += 1; draw(); }
    }, 'main');
    footer.replaceChildren(
      step ? button(t.back, () => { if (!busy) { step -= 1; draw(); } }) : button(t.cancel, () => dialog.close()), next);
    check();
    if (focus === undefined) {
      main.scrollTop = 0;
      main.querySelector('h3').focus();
    } else if (focus === 'toggle') [...main.querySelectorAll('input[type=checkbox]')].at(-1).focus();
    else main.querySelector('input[type=radio]:checked')?.focus();
  }
  draw();
}
