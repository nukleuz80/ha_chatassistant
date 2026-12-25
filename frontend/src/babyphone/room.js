import { CA_LAMP_MINUTES, caClimate, caLampMinutes } from './night-settings.js';
import { caT } from '../core/i18n.js';

export function caBabyRoomHtml() {
  return `<section class="baby-remote baby-room" data-nursery hidden aria-label="${caT('Kinderzimmer')}">
    <p data-issue role="alert"></p>
    <div class="climate">
      <span hidden><ha-icon icon="mdi:thermometer" aria-hidden="true"></ha-icon><span data-degrees></span></span>
      <span hidden><ha-icon icon="mdi:water-percent" aria-hidden="true"></ha-icon><span data-moisture></span></span>
    </div>
    <div data-lamp hidden>
      <div class="bar">
        <button type="button" data-lamp-switch aria-pressed="false" aria-label="${caT('Nachtlicht')}" title="${caT('Nachtlicht')}">
          <ha-icon icon="mdi:lightbulb-night-outline" aria-hidden="true"></ha-icon></button>
        <div><span>${caT('Nachtlicht')}</span><small data-lamp-state></small>
          <span class="ca-lamp-bar" data-lamp-bar hidden><b></b></span></div>
      </div>
      <div class="chips" role="group" aria-label="${caT('Nachtlicht ausschalten nach')}">${CA_LAMP_MINUTES.map(n =>
        `<button type="button" data-lamp-minutes="${n}">${caLampMinutes(n)}</button>`).join('')}</div>
    </div>
    <p data-lamp-error role="alert"></p>
  </section>`;
}

// The shared night light. Home Assistant runs its timer, this only counts along.
class CaBabyLamp {
  constructor(send, parts) {
    Object.assign(this, { send, minutes: 30, lamp: {}, endsAt: 0 }, parts);
    this.toggle.onclick = () => this.command(!this.lamp.on);
  }

  choose(minutes) {
    this.minutes = minutes;
    // While the lamp is off, this only chooses the time for the next start.
    if (this.lamp.on) return this.command(true);
    this.count();
  }

  async command(on) {
    this.error.textContent = '';
    this.toggle.disabled = true;
    try {
      if (!await this.send({ on, ...(on && { minutes: this.minutes }) })) throw Error();
    } catch {
      this.error.textContent = caT('Das Nachtlicht reagiert nicht. Bitte erneut versuchen.');
      this.count(); // back to the timer that is really running
    } finally { this.toggle.disabled = this.lamp.on == null; }
  }

  // Nothing without a lamp, or without the right to switch it.
  showLamp(lamp) {
    this.lamp = lamp ?? {};
    this.box.hidden = !lamp;
    const { on, remaining } = this.lamp;
    this.toggle.disabled = on == null;
    this.toggle.setAttribute('aria-pressed', String(!!on));
    this.endsAt = on && remaining ? Date.now() + 1000 * remaining : 0;
    this.count();
  }

  count() {
    clearTimeout(this.timer);
    const { on, minutes } = this.lamp;
    const left = this.endsAt - Date.now();
    this.bar.hidden = !this.endsAt;
    if (this.endsAt) this.bar.firstElementChild.style.transform = `scaleX(${Math.min(1, Math.max(0, left / 60000 / (minutes || 60)))})`;
    this.render(this.endsAt ? caT('noch {0} min', Math.max(1, Math.ceil(left / 60000))) : '',
      on ? minutes : this.minutes); // somebody else may have set the timer
    if (this.endsAt) this.timer = setTimeout(() => this.count(), 10000);
  }

  hide() {
    clearTimeout(this.timer);
    this.error.textContent = '';
  }
}

// On the screensaver in the nursery.
export class CaNightLamp extends CaBabyLamp {
  constructor(panel, send) {
    const find = key => panel.querySelector(key);
    super(send, {
      box: find('[data-night-tools]'), toggle: find('[data-night-switch]'), error: find('[data-night-error]'),
      bar: find('[data-night-bar]'), line: find('[data-night]'), level: find('[data-night-level]'),
      left: find('[data-night-left]'), select: find('[data-night-minutes]'),
    });
    this.select.onchange = () => this.choose(Number(this.select.value));
  }

  render(left, minutes) {
    const { on, brightness } = this.lamp;
    this.line.hidden = this.box.hidden;
    this.level.textContent = on == null ? caT('Nachtlicht nicht verfügbar') : !on ? caT('Nachtlicht aus')
      : typeof brightness === 'number' ? caT('Nachtlicht {0} %', brightness) : caT('Nachtlicht an');
    this.left.textContent = left;
    this.toggle.textContent = on ? caT('Nachtlicht ausschalten') : caT('Nachtlicht einschalten');
    this.select.value = String(minutes);
  }
}

// Night light and climate of the nursery on a parent device.
export class CaBabyRoom extends CaBabyLamp {
  constructor(panel, send) {
    const find = key => panel.querySelector(key);
    super(send, {
      root: find('[data-nursery]'), issue: find('[data-issue]'), temperature: find('[data-degrees]'),
      humidity: find('[data-moisture]'), box: find('[data-lamp]'), toggle: find('[data-lamp-switch]'),
      state: find('[data-lamp-state]'), error: find('[data-lamp-error]'), bar: find('[data-lamp-bar]'),
      chips: panel.querySelectorAll?.('[data-lamp-minutes]') ?? [],
    });
    for (const b of this.chips) b.onclick = () => this.choose(Number(b.dataset.lampMinutes));
  }

  show(room) {
    this.root.hidden = !room;
    if (!room) return;
    const climate = caClimate(room);
    for (const key of ['temperature', 'humidity']) {
      this[key].textContent = climate[key];
      this[key].parentElement.hidden = !climate[key];
    }
    // Only a change is read out again.
    if (this.issue.textContent !== climate.issue) this.issue.textContent = climate.issue;
    this.showLamp(room.lamp);
  }

  render(left, minutes) {
    const { on, brightness } = this.lamp;
    this.toggle.querySelector('ha-icon').setAttribute('icon', on ? 'mdi:lightbulb-night' : 'mdi:lightbulb-night-outline');
    this.state.textContent = on == null ? caT('Nicht verfügbar') : !on ? caT('Aus')
      : [typeof brightness === 'number' ? brightness + ' %' : caT('An'), left].filter(Boolean).join(' · ');
    for (const b of this.chips) b.setAttribute('aria-pressed', String(Number(b.dataset.lampMinutes) === minutes));
  }

  hide() {
    super.hide();
    this.root.hidden = true;
  }
}

