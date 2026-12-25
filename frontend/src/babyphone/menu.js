import { caSoundNames } from './detection.js';
import { caAppBatteries, caBabyStart, caBabyStartKey } from './devices.js';
import { CA_SLEEP_MINUTES, CA_SLEEP_TONES, caDimmable, caNightSettings, caSceneOptions, caSleepMinutes, caSoundOptions } from './night-settings.js';
import { caPictureBrowser, caSleepBrowser, caSleepPlayer, caUploadHtml } from './own-media.js';
import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';

export class CaBabyphoneMenu {
  async loadMenu() {
    try {
      const tabs = this.card._rt?.tabs;
      if (tabs && !tabs.leader && !await tabs.take()) return void this.error();
      return await this.send('list', { view: 'menu' });
    } catch { this.error(); }
  }

  saveStart(start) {
    try { localStorage.setItem(caBabyStartKey(this.card), JSON.stringify(start)); } catch { return; }
    this.card._rt?.broadcastUi?.('_updateView');
  }

  async blocked() {
    if (!navigator.mediaDevices?.getUserMedia) return true;
    const denied = await Promise.all(['camera', 'microphone'].map(async name => {
      // Not every browser can tell. The start itself then asks for permission.
      try { return (await navigator.permissions.query({ name })).state === 'denied'; } catch { return false; }
    }));
    return denied.includes(true);
  }

  async quickStart() {
    if (this.session || this.starting) return;
    this.starting = true;
    let context;
    try {
      // Safari only lets sound processing run if it begins within the tap.
      context = new AudioContext();
      void context.resume().catch(() => { /* start offers manual activation */ });
      const [menu, blocked] = await Promise.all([this.loadMenu(), this.blocked()]);
      if (!menu || this.session || this.destroyed) return;
      const start = caBabyStart(this.card);
      // Home Assistant only returns receivers that still exist under the same account.
      const known = start && start.targets.every(id => menu.targets?.includes(id)) &&
        start.detect.every(id => (start.profiles[id]?.targets ?? [])
          .every(key => menu.profiles?.[id]?.includes(key)));
      if (blocked || !known) {
        return void this.menu(menu, blocked ? caT('Kamera oder Mikrofon ist gesperrt. Bitte im Browser erlauben.')
          : caT('Die Einstellungen vom letzten Mal passen nicht mehr. Bitte die Empfänger prüfen.'));
      }
      const used = context;
      context = null;
      void this.start(start, used);
    } catch { this.error(); } finally {
      this.starting = false;
      void context?.close();
    }
  }

  async menu(loaded, note = '') {
    if (this.session) return;
    const menu = loaded ?? await this.loadMenu();
    if (this.session || this.destroyed || !menu) return;
    const last = caBabyStart(this.card);
    const { sources = {}, targets = [], profiles = {} } = menu;
    const { detect, classes = [] } = last
      ? { detect: last.detect, classes: last.profiles.custom?.classes } : { detect: ['baby'], ...menu };
    const saved = (id, key) => last?.profiles[id]?.[key] ?? '';
    const stations = (menu.stations ?? this.card._stations).filter(s =>
      s.station_id !== this.card._stationId && !s.is_remote);
    const stationInputs = (name, selected) => {
      const checked = s => selected.includes(s.station_id);
      const sorted = [...stations].sort((a, b) => checked(b) - checked(a));
      const list = items => `<div class="stations">${items.map(s => `
        <label><span>${caEscape(s.name)}${s.online === false || s.status === 'offline' ? `<small>${caT('Offline')}</small>` : ''}</span>
          <input type="checkbox" role="switch" name="${name}" value="${caEscape(s.station_id)}"${checked(s) ? ' checked' : ''}></label>`).join('')}</div>`;
      // Old browsers and test devices stay reachable without filling the menu.
      const main = sorted.filter(s => checked(s) || s.current !== false);
      const rest = sorted.filter(s => !main.includes(s));
      return `${main.length ? list(main) : `<p>${caT('Keine weiteren Geräte bekannt.')}</p>`}${rest.length ? `
        <details><summary>${caT('Ältere Geräte')} (${rest.length})</summary>${list(rest)}</details>` : ''}`;
    };
    const sounds = Object.entries(caSoundNames);
    const overrideInputs = id => `
      <label>${caT('Eigene Zielstationen')}${profiles[id] ? ' · ' + caT(caSoundNames[id]) : ''}
        <input type="checkbox" role="switch" name="override_${id}"${profiles[id] ? ' checked' : ''}></label>
      <div data-stations${profiles[id] ? '' : ' hidden'}>${stationInputs('targets_' + id, profiles[id] ?? [])}</div>`;
    const night = this.night;
    const players = Object.keys(this.card._hass.states || {}).filter(id => caSleepPlayer(this.card._hass, id)).sort();
    const option = (value, label, current) =>
      `<option value="${value}"${value === current ? ' selected' : ''}>${label}</option>`;
    const prefilter = last && last.cry_prefilter !== 'auto' ? last.cry_prefilter : 0;
    const batteries = caAppBatteries(this.card._hass);
    const states = this.card._hass.states || {};
    const entities = (fits, current) => {
      const ids = Object.keys(states).filter(id => fits(id, states[id].attributes?.device_class));
      // Keep a choice that is missing right now, for example after a restart.
      if (current && !ids.includes(current)) ids.push(current);
      return ids.map(id => [id, states[id]?.attributes?.friendly_name || id]).sort(([, a], [, b]) => a.localeCompare(b));
    };
    const lamps = entities(id => /^(light|switch)\./.test(id), night.light);
    const thermometers = entities((id, type) => id.startsWith('sensor.') && type === 'temperature', night.temperature);
    const hygrometers = entities((id, type) => id.startsWith('sensor.') && type === 'humidity', night.humidity);
    const hasRoom = !!(lamps.length || thermometers.length || hygrometers.length);
    const entitySelect = (name, list, current) => `<select name="${name}"><option value="">–</option>${
      list.map(([id, title]) => option(caEscape(id), caEscape(title), caEscape(current))).join('')}</select>`;
    const degree = this.card._hass.config?.unit_system?.temperature || '°C';
    const d = this.panel(`<div class="baby-body">
      ${Object.keys(sources).map(id => `<button type="button" data-watch="${caEscape(id)}">
        <ha-icon icon="mdi:video-outline" aria-hidden="true"></ha-icon>
        ${caT('Ansehen und hören')} · ${caEscape(this.name(id))}</button>`).join('')}
      <form>
        ${note ? `<p role="alert">${note}</p>` : ''}
        <p>${caT('Wer darf zusehen, mithören und Alarme erhalten?')}</p>
        ${stationInputs('targets', targets)}
        ${sounds.filter(([id]) => profiles[id]).map(([id]) =>
          `<fieldset data-route="${id}">${overrideInputs(id)}</fieldset>`).join('')}
        <fieldset><legend>${caT('Was erkennen?')}</legend>
          <div class="sounds">${sounds.map(([id, name]) => `
            <button type="button" data-detect="${id}" aria-pressed="${detect.includes(id)}">${id === 'custom' ? caT('Eigenes') : caT(name)}</button>`).join('')}
          </div>
          <p role="alert" data-invalid hidden>${caT('Bitte mindestens ein Geräusch wählen.')}</p>
        </fieldset>
        <details class="fine"><summary>${caT('Feineinstellungen')}</summary>
          ${this.card._hass.user?.is_admin && typeof menu.urgent === 'boolean' ? `
            <label>${caT('Dringender Push bei Weinen und Ausfall für alle Babyphones')}
              <input type="checkbox" role="switch" data-urgent ${menu.urgent ? 'checked' : ''}></label>` : ''}
          ${batteries.length ? `<label>${caT('Akkusensor dieses Geräts')}<select name="batterySensor">
              <option value="">–</option>
              ${batteries.map(id => option(id, caEscape(this.card._hass.states[id].attributes.friendly_name || id), night.batterySensor)).join('')}
            </select></label>
            <small>${caT('Warnt die Elterngeräte, wenn dieses Gerät nicht lädt oder der Akku unter 20 % fällt.')}</small>` : ''}
          ${hasRoom ? `<details class="night-options"><summary>${caT('Nachtlicht und Raumklima')}</summary>
            <p>${caT('Alle freigegebenen Elterngeräte sehen diese Werte. Das Nachtlicht schalten nur Benutzer, die es auch in Home Assistant dürfen.')}</p>
            <label>${caT('Nachtlicht')}${entitySelect('light', lamps, night.light)}</label>
            <label>${caT('Helligkeit beim Einschalten (%)')}<input type="number" name="lightLevel" min="1" max="100" value="${night.lightLevel}"></label>
            <label data-fade>${caT('Mit Timer sanft ausblenden')}<input type="checkbox" role="switch" name="lightFade" ${night.lightFade ? 'checked' : ''}></label>
            <label>${caT('Temperatursensor')}${entitySelect('temperature', thermometers, night.temperature)}</label>
            <label>${caT('Zu kalt unter ({0})', degree)}<input type="number" name="temperatureMin" min="-50" max="150" step="0.5" value="${night.temperatureMin ?? ''}"></label>
            <label>${caT('Zu warm über ({0})', degree)}<input type="number" name="temperatureMax" min="-50" max="150" step="0.5" value="${night.temperatureMax ?? ''}"></label>
            <label>${caT('Feuchtesensor')}${entitySelect('humidity', hygrometers, night.humidity)}</label>
            <label>${caT('Zu trocken unter (%)')}<input type="number" name="humidityMin" min="1" max="100" value="${night.humidityMin ?? ''}"></label>
            <small>${caT('Leere Grenzen melden nichts.')}</small>
          </details>` : ''}
          <details class="night-options"><summary>${caT('Bildschirmschoner')}</summary>
            <label>${caT('Motiv')}<select name="scene">
              ${caSceneOptions(night.scene, true)}
            </select></label>
            <div data-pictures hidden>
              <p data-picture-selection role="status"></p>
              <button type="button" data-picture-browse>${caT('Medien durchsuchen')}</button>
              ${caUploadHtml(this.card, 'pictures')}
              <div role="status" data-picture-status></div>
              <div data-picture-list></div>
            </div>
            <label>${caT('Start nach Inaktivität (s, 0 = aus)')}
              <input required type="number" name="delay" min="0" max="3600" value="${night.delay}"></label>
            <label>${caT('Helligkeit')}<input type="range" name="brightness" min="5" max="100" value="${night.brightness}"></label>
          </details>
          <details class="night-options"><summary>${caT('Einschlafmusik')}</summary>
            <label>${caT('Musik automatisch starten')}<select name="music">
              ${option('', caT('Aus'), night.music || night.musicSaver ? 'on' : '')}
              ${option('baby', caT('Mit dem Babyphone'), night.music ? 'baby' : '')}
              ${option('saver', caT('Mit dem Bildschirmschoner'), night.musicSaver ? 'saver' : '')}
            </select></label>
            <label>${caT('Quelle')}<select name="source">
              ${option('sound', caT('Klang'), night.source)}
              ${option('library', caT('Eigene Musik'), night.source)}
              ${option('speaker', caT('Lautsprecher'), night.source)}
            </select></label>
            <label data-source="sound">${caT('Klang')}<select name="sound">
              ${caSoundOptions(night.sound)}
            </select></label>
            <label data-tone>${caT('Instrument')}<select name="tone">
              ${Object.entries(CA_SLEEP_TONES).map(([id, name]) => option(id, caT(name), night.tone)).join('')}
            </select></label>
            <div data-source="library">
              <p data-selection role="status"></p>
              ${caUploadHtml(this.card, 'music')}
              <label>${caT('Wiederholen')}<input type="checkbox" role="switch" name="repeat" ${night.repeat ? 'checked' : ''}></label>
            </div>
            <label data-shuffle>${caT('Zufällige Reihenfolge')}<input type="checkbox" role="switch" name="shuffle" ${night.shuffle ? 'checked' : ''}></label>
            <div data-source="speaker">
              <label>${caT('Lautsprecher')}<select name="player">
                <option value="">–</option>
                ${players.map(id => option(id, caEscape(this.card._hass.states[id].attributes?.friendly_name || id), night.player)).join('')}
              </select></label>
              <div data-manual>
                <label>${caT('Medien-ID')}<input type="text" name="mediaId" placeholder="spotify:playlist:…"></label>
                <label>${caT('Medientyp')}<input type="text" name="mediaType" placeholder="music / playlist"></label>
              </div>
              <div data-assistant>
                <p data-chosen role="status"></p>
                <label>${caT('Musik suchen')}<input type="search" data-query maxlength="200" enterkeyhint="search" placeholder="${caT('z. B. Schlaflieder')}"></label>
                <button type="button" data-search>${caT('Suchen')}</button>
                <label data-similar>${caT('Danach endlos ähnliche Musik')}<input type="checkbox" role="switch" name="similar" ${night.similar ? 'checked' : ''}></label>
              </div>
            </div>
            <button type="button" data-browse>${caT('Medien durchsuchen')}</button>
            <div role="status" data-media-status></div>
            <div data-media-list></div>
            <label>${caT('Lautstärke')}<input type="range" name="volume" min="1" max="100" value="${night.volume}"></label>
            <label>${caT('Minimale Lautstärke (%)')}<input required type="number" name="volumeMin" min="1" max="100" value="${night.volumeMin}"></label>
            <label>${caT('Maximale Lautstärke (%)')}<input required type="number" name="volumeMax" min="1" max="100" value="${night.volumeMax}"></label>
            <label>${caT('Musik-Timer')}<select name="minutes">
              ${CA_SLEEP_MINUTES.map(n => option(n, caSleepMinutes(n), night.minutes)).join('')}
            </select></label>
            <label>${caT('Bei Weinen leiser stellen')}<input type="checkbox" role="switch" name="duck" ${night.duck ? 'checked' : ''}></label>
          </details>
          ${sounds.map(([id, name]) => `
            <fieldset data-options="${id}" ${detect.includes(id) ? '' : 'hidden disabled'}>
              <input type="hidden" name="detect" value="${id}">
              ${id === 'custom' ? `<label>${caT('YAMNet-Klassen (0–520, mit Komma trennen)')}<input name="classes" placeholder="70, 78" value="${classes.join(', ')}"></label>` : ''}
              <details><summary>${caT('Einstellungen')} · ${caT(name)}</summary>
                <label>${caT('Mindestscore')}<input type="number" name="min_score_${id}" min="0.001" max="1" step="0.001" placeholder="${id === 'baby' ? '–' : '0.2'}" value="${saved(id, 'min_score')}"></label>
                <label>${caT('Mindestdauer (s)')}<input type="number" name="duration_${id}" min="${id === 'baby' ? 2 : 1}" max="30" value="${saved(id, 'duration')}"></label>
                <label>${caT('Alarmpause (s)')}<input type="number" name="cooldown_${id}" min="5" max="3600" value="${saved(id, 'cooldown')}"></label>
                ${stations.length && !profiles[id] ? overrideInputs(id) : ''}
              </details>
            </fieldset>
          `).join('')}
          <label data-priority hidden>${caT('Baby hat Vorrang vor Katze')}<input type="checkbox" role="switch" name="priority" disabled${last?.priority.length ? ' checked' : ''}></label>
          <label data-baby>${caT('Weinerkennung')}<select name="cry_sensitivity">
            ${[['low', caT('Niedrig')], ['medium', caT('Mittel')], ['high', caT('Hoch')]]
              .map(([id, name]) => option(id, name, last?.cry_sensitivity ?? 'medium')).join('')}
          </select></label>
          <label>${caT('Vorfilter automatisch einmessen (25 s)')}<input type="checkbox" role="switch" name="auto"${prefilter ? '' : ' checked'}></label>
          <label>${caT('Vorfilter (höher erfasst leisere Töne)')}<input type="range" name="cry_prefilter" min="1" max="100" value="${prefilter || 80}"${prefilter ? '' : ' disabled'}></label>
          <label data-baby>${caT('Empfindlichkeit bei Lautstärkealarm')}<input type="range" name="sensitivity" min="1" max="100" value="${last?.sensitivity ?? 60}"></label>
          <label>${caT('Mindestdauer (s)')}<input required type="number" name="duration" min="1" max="30" value="${last?.duration ?? 2}"></label>
          <label>${caT('Alarmpause (s)')}<input required type="number" name="cooldown" min="5" max="3600" value="${last?.cooldown ?? 60}"></label>
          ${this.card._hass.user?.is_admin ? `<button type="button" data-reset>${caT('Gelerntes zurücksetzen')}</button>` : ''}
        </details>
        <footer>
          <label>${caT('Bildschirm abdunkeln')}<input type="checkbox" role="switch" name="dark"${last?.dark ? ' checked' : ''}></label>
          <button class="doorbell-btn" type="submit">${caT('Babyphone starten')}</button>
        </footer>
      </form></div>`, undefined, { menu: true });
    const lamp = d.querySelector('[name="light"]');
    const fading = () => { d.querySelector('[data-fade]').hidden = !caDimmable(lamp.value, states[lamp.value]); };
    if (hasRoom) {
      lamp.onchange = fading;
      fading();
    }
    const library = caSleepBrowser(d, this.card, night);
    const pictures = caPictureBrowser(d, this.card, night);
    const urgent = d.querySelector('[data-urgent]');
    if (urgent) urgent.onchange = async () => {
      urgent.disabled = true;
      try {
        if (!await this.send('list', { view: 'settings', urgent: urgent.checked })) throw Error();
      } catch {
        urgent.checked = !urgent.checked;
        this.error();
      } finally { urgent.disabled = false; }
    };
    const reset = d.querySelector('[data-reset]');
    if (reset) reset.onclick = async () => {
      if (!window.confirm(caT('Alle Beispiele und persönlichen Gewichte löschen?'))) return;
      try {
        await this.card._hass.callService('chatassistant', 'babyphone_reset', {});
        d.close();
      } catch { this.error(); }
    };
    const updateProfiles = () => {
      const baby = !d.querySelector('[data-options="baby"]').disabled;
      for (const field of d.querySelectorAll('[data-baby]')) field.hidden = !baby;
      const priority = d.querySelector('[name="priority"]');
      priority.disabled = !baby || d.querySelector('[data-options="cat"]').disabled;
      d.querySelector('[data-priority]').hidden = priority.disabled;
    };
    for (const chip of d.querySelectorAll('[data-detect]')) {
      // Keep saved grants visible next to the common list, even with fine-tuning closed.
      const id = chip.dataset.detect;
      const settings = d.querySelector(`[data-options="${id}"]`);
      const route = profiles[id] ? d.querySelector(`[data-route="${id}"]`) : settings;
      chip.onclick = () => {
        const selected = settings.disabled;
        chip.setAttribute('aria-pressed', String(selected));
        settings.hidden = settings.disabled = !selected;
        if (route !== settings) route.hidden = route.disabled = !selected;
        d.querySelector('[data-invalid]').hidden = true;
        updateProfiles();
      };
      const override = route.querySelector('[name^="override_"]');
      if (override) override.onchange = () => {
        route.querySelector('[data-stations]').hidden = !override.checked;
      };
    }
    updateProfiles();
    const auto = d.querySelector('[name="auto"]');
    auto.onchange = () => { d.querySelector('[name="cry_prefilter"]').disabled = auto.checked; };
    // Reveal invalid controls before the browser tries to focus them, even in nested details.
    for (const section of d.querySelectorAll('details')) {
      section.addEventListener('invalid', () => { section.open = true; }, true);
    }
    for (const b of d.querySelectorAll('[data-watch]')) b.onclick = () => {
      d.close();
      this.watch(b.dataset.watch, sources[b.dataset.watch]);
    };
    d.querySelector('form').onsubmit = e => {
      e.preventDefault();
      const f = new FormData(e.target);
      const detect = f.getAll('detect');
      const profiles = {};
      for (const id of detect) {
        const settings = {};
        for (const key of ['min_score', 'duration', 'cooldown']) {
          const value = f.get(key + '_' + id);
          if (value) settings[key] = Number(value);
        }
        if (f.has('override_' + id)) settings.targets = f.getAll('targets_' + id);
        if (Object.keys(settings).length) profiles[id] = settings;
      }
      const classes = String(f.get('classes')).split(',').map(v => v.trim());
      if (!detect.length) {
        d.querySelector('[data-invalid]').hidden = false;
        d.querySelector('[data-detect]').focus();
        return;
      }
      if (detect.includes('custom') && (classes.length > 521 ||
          classes.some(v => !/^[0-9]+$/.test(v) || Number(v) > 520))) {
        const field = e.target.querySelector('[name="classes"]');
        field.setCustomValidity(caT('Bitte die YAMNet-Klassen prüfen.'));
        field.reportValidity();
        field.setCustomValidity('');
        return;
      }
      const limit = key => f.get(key) ? Number(f.get(key)) : null;
      const [coldest, warmest] = [limit('temperatureMin'), limit('temperatureMax')];
      if (coldest !== null && warmest !== null && coldest >= warmest) {
        const field = e.target.querySelector('[name="temperatureMax"]');
        field.setCustomValidity(caT('Muss höher sein als die untere Grenze.'));
        field.reportValidity();
        field.setCustomValidity('');
        return;
      }
      if (detect.includes('custom')) profiles.custom = { ...profiles.custom, classes: classes.map(Number) };
      this.night = caNightSettings({
        scene: f.get('scene'), delay: Number(f.get('delay')), brightness: Number(f.get('brightness')),
        music: f.get('music') === 'baby', musicSaver: f.get('music') === 'saver', sound: f.get('sound'), tone: f.get('tone'), volume: Number(f.get('volume')),
        volumeMin: Number(f.get('volumeMin')), volumeMax: Number(f.get('volumeMax')),
        source: f.get('source'), ...library, ...pictures, shuffle: f.has('shuffle'), repeat: f.has('repeat'), similar: f.has('similar'),
        player: f.get('player'), mediaId: f.get('mediaId'), mediaType: f.get('mediaType'),
        minutes: Number(f.get('minutes')), duck: f.has('duck'),
        batterySensor: batteries.length ? f.get('batterySensor') : night.batterySensor,
        ...(hasRoom ? {
          light: f.get('light'), lightLevel: Number(f.get('lightLevel')), lightFade: f.has('lightFade'), temperature: f.get('temperature'), temperatureMin: coldest,
          temperatureMax: warmest, humidity: f.get('humidity'), humidityMin: limit('humidityMin'),
        } : {}),
      });
      this.saveNight();
      d.close();
      this.start({
        detect, profiles, priority: detect.includes('baby') && f.has('priority') ? ['baby', 'cat'] : [],
        targets: f.getAll('targets'), sensitivity: Number(f.get('sensitivity')),
        cry_sensitivity: f.get('cry_sensitivity'), cry_prefilter: f.has('auto') ? 'auto' : Number(f.get('cry_prefilter')),
        duration: Number(f.get('duration')), cooldown: Number(f.get('cooldown')), dark: f.has('dark'),
      });
    };
  }
}

