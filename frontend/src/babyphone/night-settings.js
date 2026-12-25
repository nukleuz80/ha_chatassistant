import { caIsGerman, caT } from '../core/i18n.js';
import { CA_VERSION } from '../header.js';

// Drawn by babyphone/scenes.mjs. The starry sky and the moon need no module.
export const CA_NIGHT_SCENES = {
  fireflies: 'Glühwürmchen-Wiese',
  sheep: 'Schäfchen zählen',
  mushrooms: 'Pilzwald',
  dragon: 'Kleiner Drache',
  train: 'Wolkenzug der Kuscheltiere',
  whale: 'Wal und Quallen',
  fox: 'Fuchs im Winterwald',
  lighthouse: 'Leuchtturm',
  space: 'Weltraum-Reise',
  sleigh: 'Schlittenfahrt',
  owls: 'Eulenfamilie',
  balloons: 'Heißluftballons',
  pond: 'Seerosenteich',
  nighttrain: 'Nachtzug',
  polarbears: 'Nordlicht mit Eisbären',
  dinos: 'Schlafende Dinos',
  treehouse: 'Baumhaus im Regen',
  turtle: 'Meeresschildkröten',
  lanterns: 'Laternenfest',
  hedgehogs: 'Igelfamilie im Herbstlaub',
  kitten: 'Kätzchen am Fenster',
  koalas: 'Schlafende Koalas',
  sailboat: 'Segelboot im Mondlicht',
  penguins: 'Pinguine auf der Eisscholle',
  unicorn: 'Einhorn auf der Wolke',
};

export const CA_NIGHT_NAMES = { stars: 'Sternenhimmel', moon: 'Mond', ...CA_NIGHT_SCENES };

export const caOption = (id, name, current) => `<option value="${id}" ${id === current ? 'selected' : ''}>${name}</option>`;
export const caSceneOptions = (current, own) => Object.entries({ ...CA_NIGHT_NAMES, ...(own && { own: 'Eigene Bilder' }) })
  .map(([id, name]) => caOption(id, caT(name), current)).join('');

// The notes and the newer sounds are in babyphone/songs.mjs.
export const CA_SLEEP_SONGS = {
  songs: 'Alle Lieder',
  brahms: 'Guten Abend, gut’ Nacht',
  stars: 'Weißt du, wie viel Sternlein stehen',
  kindlein: 'Schlaf, Kindlein, schlaf',
  moon: 'Der Mond ist aufgegangen',
  flowers: 'Die Blümelein, sie schlafen',
  prince: 'Schlafe, mein Prinzchen, schlaf ein',
  twinkle: 'Funkel, funkel, kleiner Stern',
  tired: 'Müde bin ich, geh zur Ruh',
  jacques: 'Bruder Jakob',
  lune: 'Au clair de la lune',
  land: 'Kein schöner Land',
  schubert: 'Schlafe, schlafe, holder, süßer Knabe',
};
const CA_SLEEP_NOISES = {
  box: 'Spieluhr', pink: 'Rosa Rauschen', ocean: 'Meeresrauschen',
  rain: 'Regen', heart: 'Herzschlag', wind: 'Sanfter Wind', brook: 'Bachplätschern', fire: 'Lagerfeuer',
  crickets: 'Grillen in der Sommernacht', purr: 'Katzenschnurren', train: 'Zugfahrt',
};
export const CA_SLEEP_SOUNDS = { ...CA_SLEEP_NOISES, ...CA_SLEEP_SONGS };
export const caSoundOptions = current => [['Lieder', CA_SLEEP_SONGS], ['Klänge', CA_SLEEP_NOISES]]
  .map(([group, sounds]) => `<optgroup label="${caT(group)}">${Object.entries(sounds)
    .map(([id, name]) => caOption(id, caT(name), current)).join('')}</optgroup>`).join('');
export const CA_SLEEP_TONES = {
  box: 'Spieluhr', harp: 'Harfe', bells: 'Glockenspiel', piano: 'Sanftes Klavier', kalimba: 'Kalimba',
};
export const CA_SLEEP_MINUTES = [0, 15, 30, 60];
export const caSleepMinutes = n => n ? n + ' min' : caT('Aus');
export const CA_LAMP_MINUTES = [15, 30, 60, 0];
export const caLampMinutes = n => n ? n + ' min' : caT('Ohne Timer');

export function caNightScenes() {
  return import(`/chatassistant_card/babyphone/scenes.mjs?v=${encodeURIComponent(CA_VERSION)}`);
}

export function caSleepSongs() {
  return import(`/chatassistant_card/babyphone/songs.mjs?v=${encodeURIComponent(CA_VERSION)}`);
}

// Sender preferences stay on this device, outside the station protocol.
export function caNightSettings(raw) {
  const number = (value, min, max, fallback) =>
    Number.isInteger(value) && value >= min && value <= max ? value : fallback;
  const text = value => typeof value === 'string' ? value.trim() : '';
  const degrees = value => Number.isFinite(value) && value >= -50 && value <= 150 ? value : null;
  const volumeMin = number(raw?.volumeMin, 1, 100, 1);
  const volumeMax = Math.max(volumeMin, number(raw?.volumeMax, 1, 100, 100));
  return {
    scene: Object.hasOwn(CA_NIGHT_NAMES, raw?.scene) || (raw?.scene === 'own' && text(raw.imageId)) ? raw.scene : 'stars',
    imageId: text(raw?.imageId),
    imageTitle: text(raw?.imageTitle),
    imageFolder: raw?.imageFolder === true,
    delay: number(raw?.delay, 0, 3600, 30),
    brightness: number(raw?.brightness, 5, 100, 40),
    music: raw?.music === true,
    musicSaver: raw?.music !== true && raw?.musicSaver === true,
    source: ['library', 'speaker'].includes(raw?.source) ? raw.source : 'sound',
    sound: Object.hasOwn(CA_SLEEP_SOUNDS, raw?.sound) ? raw.sound : 'box',
    tone: Object.hasOwn(CA_SLEEP_TONES, raw?.tone) ? raw.tone : 'box',
    libraryId: text(raw?.libraryId),
    libraryTitle: text(raw?.libraryTitle),
    folder: raw?.folder === true,
    shuffle: raw?.shuffle === true,
    repeat: raw?.repeat === true,
    player: text(raw?.player),
    mediaId: text(raw?.mediaId),
    mediaType: text(raw?.mediaType),
    mediaTitle: text(raw?.mediaTitle),
    similar: raw?.similar === true,
    volumeMin,
    volumeMax,
    volume: Math.min(volumeMax, Math.max(volumeMin, number(raw?.volume, 1, 100, 25))),
    minutes: CA_SLEEP_MINUTES.includes(raw?.minutes) ? raw.minutes : 30,
    duck: raw?.duck === true,
    batterySensor: text(raw?.batterySensor),
    light: text(raw?.light),
    lightLevel: number(raw?.lightLevel, 1, 100, 10),
    lightFade: raw?.lightFade !== false,
    temperature: text(raw?.temperature),
    temperatureMin: degrees(raw?.temperatureMin),
    temperatureMax: degrees(raw?.temperatureMax),
    humidity: text(raw?.humidity),
    humidityMin: number(raw?.humidityMin, 1, 100, null),
  };
}

// The night light and the sensors this device shares with the parents it lets in.
export function caBabyRoom(night) {
  return {
    ...(night.light && { light: night.light, brightness: night.lightLevel, fade: night.lightFade }),
    ...(night.temperature && {
      temperature: night.temperature,
      ...(night.temperatureMin !== null && { temperature_min: night.temperatureMin }),
      ...(night.temperatureMax !== null && { temperature_max: night.temperatureMax }),
    }),
    ...(night.humidity && {
      humidity: night.humidity,
      ...(night.humidityMin !== null && { humidity_min: night.humidityMin }),
    }),
  };
}

const CA_CLIMATE_ISSUES = {
  hot: 'Im Kinderzimmer ist es zu warm.', cold: 'Im Kinderzimmer ist es zu kalt.', dry: 'Die Luft im Kinderzimmer ist zu trocken.',
};

// Without its modes, for example while it is unavailable, a lamp may be dimmable.
export function caDimmable(id, state) {
  const modes = state?.attributes?.supported_color_modes;
  return id.startsWith('light.') && (!modes || modes.some(mode => !['onoff', 'unknown'].includes(mode)));
}

export function caClimate(room) {
  const { temperature, humidity, unit = '°C' } = room ?? {};
  const value = (number, digits) => typeof number !== 'number' ? '–'
    : caIsGerman() ? number.toFixed(digits).replace('.', ',') : number.toFixed(digits);
  return {
    temperature: temperature === undefined ? '' : value(temperature, 1) + ' ' + unit,
    humidity: humidity === undefined ? '' : value(humidity, 0) + ' %',
    issue: (room?.issues ?? []).filter(id => Object.hasOwn(CA_CLIMATE_ISSUES, id)).map(id => caT(CA_CLIMATE_ISSUES[id])).join(' '),
  };
}

