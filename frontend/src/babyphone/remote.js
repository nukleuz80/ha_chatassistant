import { CA_SLEEP_SOUNDS, caSceneOptions, caSleepMinutes } from './night-settings.js';
import { caT } from '../core/i18n.js';

export function caBabyRemoteHtml() {
  const button = (attributes, icon, label) => `<button type="button" ${attributes} aria-label="${label}" title="${label}">
    <ha-icon icon="mdi:${icon}" aria-hidden="true"></ha-icon></button>`;
  return `<section class="baby-remote" data-remote hidden aria-label="${caT('Einschlafmusik')}">
    <div class="bar">
      ${button('data-play', 'play', caT('Musik starten'))}
      <div><span data-title></span><small data-left role="status"></small></div>
      ${button('data-next', 'skip-next', caT('Nächster Titel'))}
      ${button('data-more aria-expanded="false"', 'chevron-down', caT('Lautstärke, Klang und Timer'))}
    </div>
    <p data-error role="alert"></p>
    <div data-details hidden>
      <label class="vol"><ha-icon icon="mdi:volume-medium" aria-hidden="true"></ha-icon>
        <input type="range" data-level aria-label="${caT('Lautstärke')}"><output></output></label>
      <small class="limits"><span data-min></span><span data-max></span></small>
      <small>${caT('Musik-Timer')}</small>
      <div class="chips" role="group" aria-label="${caT('Musik-Timer')}">${[15, 30, 60, 0].map(n =>
        `<button type="button" data-minutes="${n}">${caSleepMinutes(n)}</button>`).join('')}</div>
      <small>${caT('Quelle')}</small>
      <div data-sources></div>
      <label class="motif" hidden><small>${caT('Bildschirmschoner')}</small><select data-motif>${caSceneOptions()}</select></label>
    </div>
  </section>`;
}

// The sleep music player of the sender, mirrored on a parent device.
export class CaBabyRemote {
  constructor(panel, send) {
    const find = key => panel.querySelector(key);
    Object.assign(this, {
      send, root: find('[data-remote]'), start: find('[data-play]'), title: find('[data-title]'), left: find('[data-left]'),
      next: find('[data-next]'), error: find('[data-error]'), level: find('[data-level]'), output: find('output'),
      min: find('[data-min]'), max: find('[data-max]'), sources: find('[data-sources]'),
      timers: panel.querySelectorAll?.('[data-minutes]') ?? [], motif: find('[data-motif]'),
    });
    this.motif.onchange = () => this.command({ command: 'scene', scene: this.motif.value });
    const more = find('[data-more]'), details = find('[data-details]');
    more.onclick = () => {
      details.hidden = !details.hidden;
      more.setAttribute('aria-expanded', String(!details.hidden));
      more.querySelector('ha-icon').setAttribute('icon', details.hidden ? 'mdi:chevron-down' : 'mdi:chevron-up');
      // The list is longer than its box, so start at the current sound.
      const current = this.buttons?.find(([id]) => id === this.state.sound)?.[1];
      if (current) this.sources.scrollTop = current.offsetTop - this.sources.offsetTop - 44;
    };
    this.start.onclick = () => this.command({ command: this.state.playing ? 'stop' : 'play' });
    this.next.onclick = () => this.command({ command: 'next' });
    for (const b of this.timers) b.onclick = () => this.command({ command: 'timer', minutes: Number(b.dataset.minutes) });
    this.level.oninput = () => {
      this.output.textContent = this.level.value + ' %';
      this.dragged = Date.now();
      // Stay below the server limit for commands and always send the last value.
      this.slide ??= setTimeout(() => {
        this.slide = null;
        void this.command({ command: 'volume', volume: Number(this.level.value) });
      }, 150);
    };
  }

  async command(data) {
    this.error.textContent = this.state.error;
    try {
      if (!await this.send(data)) throw Error();
    } catch {
      this.error.textContent = caT('Musik konnte nicht gesteuert werden. Bitte erneut versuchen.');
    }
  }

  name(id) {
    return id === 'library' ? caT('Eigene Musik') : id === 'speaker' ? caT('Lautsprecher')
      : Object.hasOwn(CA_SLEEP_SOUNDS, id) ? caT(CA_SLEEP_SOUNDS[id]) : id;
  }

  show(state) {
    const label = state.playing ? caT('Musik stoppen') : caT('Musik starten');
    this.state = state;
    this.root.hidden = false;
    this.start.setAttribute('aria-label', label);
    this.start.title = label;
    this.start.querySelector('ha-icon').setAttribute('icon', state.playing ? 'mdi:stop' : 'mdi:play');
    // Sounds have a name in the language of this device.
    this.title.textContent = state.sound !== 'songs' && Object.hasOwn(CA_SLEEP_SOUNDS, state.sound) ? this.name(state.sound)
      : state.title || this.name(state.sound);
    this.next.hidden = !state.skip;
    this.error.textContent = state.error;
    this.min.textContent = caT('min. {0}', state.volume_min + ' %');
    this.max.textContent = caT('max. {0}', state.volume_max + ' %');
    this.level.min = state.volume_min;
    this.level.max = state.volume_max;
    // Do not pull the slider away under the finger.
    if (!this.slide && Date.now() - (this.dragged || 0) > 1000) {
      this.level.value = state.volume;
      this.output.textContent = state.volume + ' %';
    }
    for (const b of this.timers) b.setAttribute('aria-pressed', String(Number(b.dataset.minutes) === state.minutes));
    this.list(state);
    // Older devices in the nursery do not report their scene.
    this.motif.parentElement.hidden = !state.scene;
    if (!!state.own_scene !== this.ownScene) {
      this.ownScene = !!state.own_scene;
      this.motif.innerHTML = caSceneOptions(state.scene, this.ownScene);
    }
    if (state.scene) this.motif.value = state.scene;
    this.endsAt = state.playing && state.remaining ? Date.now() + 1000 * state.remaining : 0;
    this.count();
  }

  list({ sources = [], sound }) {
    const key = sources.join();
    if (key !== this.listed) {
      this.listed = key;
      this.buttons = sources.map(id => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = this.name(id);
        b.onclick = () => this.command({ command: 'source', sound: id });
        return [id, b];
      });
      this.sources.replaceChildren(...this.buttons.map(([, b]) => b));
    }
    for (const [id, b] of this.buttons ?? []) b.setAttribute('aria-pressed', String(id === sound));
  }

  count() {
    clearTimeout(this.timer);
    const { playing, minutes } = this.state;
    const left = Math.max(1, Math.ceil((this.endsAt - Date.now()) / 60000));
    const text = !playing ? caT('Aus') : this.endsAt ? caT('noch {0} min', left)
      : minutes === 0 ? caT('Läuft ohne Timer') : caT('Läuft');
    if (this.left.textContent !== text) this.left.textContent = text;
    if (this.endsAt) this.timer = setTimeout(() => this.count(), 10000);
  }

  hide() {
    clearTimeout(this.timer);
    clearTimeout(this.slide);
    this.slide = null;
    this.root.hidden = true;
  }
}

