import { CA_SLEEP_SONGS } from './night-settings.js';
import { caT } from '../core/i18n.js';

export function caAudioItem(item) {
  return item.can_play && item.media_content_id &&
    (item.media_content_type?.startsWith('audio/') || ['music', 'track', 'audio'].includes(item.media_class));
}

// Browsers only download an SVG file from the media folder.
function caPictureItem(item) {
  return item.can_play && item.media_content_id && /^(image|video)\//.test(item.media_content_type) &&
    item.media_content_type !== 'image/svg+xml';
}

// iPhones only convert their photos to JPEG if the list names the formats.
const CA_OWN_MEDIA = {
  music: {
    folder: 'babyphone/music', accept: 'audio/*', fits: caAudioItem, hints: [
      'Format: am besten MP3 oder M4A (AAC). Andere Formate hängen vom Browser ab.',
      'Größe: höchstens 20 MB je Datei.',
      'Ohne Kopierschutz. Der Dateiname erscheint als Titel.',
    ],
  },
  pictures: {
    folder: 'babyphone/pictures', accept: 'image/jpeg,image/png,image/webp,image/gif,video/mp4,video/webm', fits: caPictureItem, hints: [
      'Bilder: JPEG, PNG, WebP oder GIF, am besten 1920 Pixel an der langen Seite.',
      'Videos: MP4 (H.264) oder WebM. Sie laufen ohne Ton, am besten höchstens Full HD.',
      'Größe: höchstens 20 MB je Datei.',
      'Ausrichtung wie beim Gerät im Kinderzimmer, sonst bleiben dunkle Ränder. Dunkle, ruhige Motive eignen sich am besten.',
      'Nicht möglich: HEIC, SVG und MOV.',
    ],
  },
};
// Home Assistant accepts 20 MB for the whole request.
const CA_UPLOAD_MAX = 20 * 1024 * 1024 - 16384;

const caBrowseMedia = (card, id) => card._hass.callWS({ type: 'media_source/browse_media', media_content_id: id });

// The folder for own files in the first media directory of Home Assistant.
async function caOwnFolder(card, kind) {
  const root = await caBrowseMedia(card, 'media-source://media_source');
  const id = [root, ...(root.children || [])]
    .map(item => /^media-source:\/\/media_source\/[^/]+/.exec(item.media_content_id)?.[0]).find(Boolean);
  if (!id) throw Error();
  return id + '/' + CA_OWN_MEDIA[kind].folder;
}

async function caUploadMedia(card, kind, files, progress) {
  const { accept } = CA_OWN_MEDIA[kind];
  const target = await caOwnFolder(card, kind);
  // Home Assistant would overwrite a file of the same name, and phones like to
  // call every photo the same. The first upload creates the folder.
  const names = new Set(await caBrowseMedia(card, target)
    .then(result => (result.children || []).map(item => item.title), () => []));
  const failed = [];
  let done = 0;
  for (const file of files) {
    progress(done + failed.length + 1);
    const [, base, end] = /^(.*?)(\.[^.]*)?$/.exec(file.name.replace(/[\\/~]|\.{2,}/g, '_'));
    let name = base + (end || '');
    for (let i = 2; names.has(name); i++) name = `${base}-${i}${end || ''}`;
    const refuse = reason => { failed.push(`${file.name} (${reason})`); };
    if (!accept.split(',').some(type => type.endsWith('/*') ? file.type.startsWith(type.slice(0, -1)) : type === file.type)) {
      refuse(caT('Format nicht unterstützt'));
      continue;
    }
    if (file.size > CA_UPLOAD_MAX) {
      refuse(caT('{0} MB, höchstens 20 MB', Math.ceil(file.size / 1048576)));
      continue;
    }
    try {
      const form = new FormData();
      form.append('media_content_id', target);
      form.append('file', file, name);
      const answer = await card._hass.fetchWithAuth('/api/media_source/local_source/upload', { method: 'POST', body: form });
      if (!answer.ok) throw Error();
      names.add(name);
      done++;
    } catch { refuse(caT('Übertragung fehlgeschlagen')); }
  }
  return { target, done, failed };
}

export function caSleepPlayer(hass, id) {
  return /^media_player\.[a-z0-9_]+$/.test(id) && hass.states?.[id];
}

export const caMusicAssistant = (hass, id) => hass.entities?.[id]?.platform === 'music_assistant';

// Browse the media of Home Assistant or of a speaker in the start dialog.
function caMediaList(card, { browse, list, status }, { fits, speaker, choose }) {
  let request = 0;
  function reset() {
    request++;
    list.textContent = status.textContent = '';
  }

  function button(label, click, ariaLabel) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    if (ariaLabel) b.setAttribute('aria-label', ariaLabel);
    b.onclick = click;
    list.appendChild(b);
  }

  async function open(path) {
    const current = ++request;
    const player = speaker?.();
    const parent = path.at(-1);
    list.textContent = '';
    status.textContent = caT('Laden …');
    if (parent) button(caT('Zurück'), () => open(path.slice(0, -1)));
    try {
      const hass = card._hass;
      if (player && !caSleepPlayer(hass, player.value)) {
        status.textContent = caT('Bitte einen Lautsprecher wählen.');
        return;
      }
      const result = await (player ? hass.callWS({
        type: 'media_player/browse_media', entity_id: player.value,
        ...(parent && { media_content_id: parent.media_content_id, media_content_type: parent.media_content_type }),
      }) : caBrowseMedia(card, parent?.media_content_id || ''));
      if (current !== request) return;
      const pick = (item, folder = false) => {
        choose(item, folder, player);
        reset();
        browse.focus();
      };
      const children = result.children || [];
      const usable = item => player ? item.can_play : fits(item);
      const items = children.filter(item => item.can_expand || usable(item));
      status.textContent = items.length ? result.title : caT('Keine passenden Medien gefunden.');
      if (!player && children.some(fits) && (parent || result.media_content_id)) {
        button(caT('Diesen Ordner wählen'), () => pick(parent || result, true));
      }
      for (const item of items) {
        const title = item.title || item.media_content_id;
        if (item.can_expand) button('› ' + title, () => open([...path, item]), caT('{0} öffnen', title));
        if (usable(item)) {
          const icon = item.media_content_type?.startsWith('image/') ? '▣ ' : item.media_content_type?.startsWith('video/') ? '▶ ' : '♪ ';
          button(icon + title, () => pick(item), caT('{0} auswählen', title));
        }
      }
      list.scrollTop = 0;
      list.firstElementChild?.focus();
    } catch {
      if (current === request) status.textContent = caT('Medien nicht verfügbar. Verbindung und Berechtigungen prüfen.');
    }
  }
  browse.onclick = () => open([]);
  // Show the answer to a search in the same list.
  reset.search = async load => {
    const current = ++request;
    list.textContent = '';
    status.textContent = caT('Laden …');
    try {
      const items = await load();
      if (current !== request) return;
      status.textContent = items.length ? caT('{0} Treffer', items.length) : caT('Keine passenden Medien gefunden.');
      for (const item of items) {
        const kind = { playlist: caT('Playlist'), radio: caT('Radio'), album: caT('Album'), track: caT('Titel') }[item.media_content_type];
        button([item.title, item.artist, kind].filter(Boolean).join(' · '), () => {
          choose(item, false, speaker());
          reset();
          browse.focus();
        }, caT('{0} auswählen', item.title));
      }
      list.scrollTop = 0;
    } catch {
      if (current === request) status.textContent = caT('Medien nicht verfügbar. Verbindung und Berechtigungen prüfen.');
    }
  };
  return reset;
}

export function caUploadHtml(card, kind) {
  // The hints also help with files put into the folder by other means.
  const { hints, accept } = CA_OWN_MEDIA[kind];
  const list = `<ul class="media-hints" id="ca-hints-${kind}">${hints.map(hint => `<li>${caT(hint)}</li>`).join('')}</ul>`;
  // Home Assistant only accepts media uploads from administrators.
  return list + (card._hass.user?.is_admin ? `<button type="button" data-upload="${kind}" aria-describedby="ca-hints-${kind}">${caT('Dateien hochladen')}</button>
    <input type="file" data-files="${kind}" accept="${accept}" multiple hidden>` : '');
}

// Upload files into the folder of this kind and select it, or select it as
// soon as somebody has put files there by other means.
function caOwnMedia(dialog, card, kind, { status, chosen, choose, reset }) {
  const { fits, folder } = CA_OWN_MEDIA[kind];
  const select = id => choose({ media_content_id: id, title: folder }, true);
  const button = dialog.querySelector(`[data-upload="${kind}"]`);
  const input = dialog.querySelector(`[data-files="${kind}"]`);
  if (button && input) {
    button.onclick = () => input.click();
    input.onchange = async () => {
      const files = [...input.files];
      input.value = ''; // the same file can be chosen again
      if (!files.length) return;
      button.disabled = true;
      reset();
      try {
        const { target, done, failed } = await caUploadMedia(card, kind, files,
          n => { status.textContent = caT('Hochladen {0} von {1} …', n, files.length); });
        if (done) select(target);
        status.textContent = [
          done && caT('Hochgeladen nach {0}: {1}', folder, done),
          failed.length && caT('Nicht hochgeladen: {0}', failed.join(', ')),
        ].filter(Boolean).join(' · ');
      } catch {
        status.textContent = caT('Medien nicht verfügbar. Verbindung und Berechtigungen prüfen.');
      } finally { button.disabled = false; }
    };
  }
  return async () => {
    if (chosen()) return;
    try {
      const target = await caOwnFolder(card, kind);
      const { children } = await caBrowseMedia(card, target);
      if (children?.some(fits) && !chosen()) select(target);
    } catch { /* there is no such folder yet */ }
  };
}

// Keep only the library selection, never a resolved URL or a snapshot of the folder.
export function caSleepBrowser(dialog, card, night) {
  const field = name => dialog.querySelector(`[name="${name}"]`);
  const source = field('source'), player = field('player');
  const browse = dialog.querySelector('[data-browse]');
  const status = dialog.querySelector('[data-media-status]');
  const selection = dialog.querySelector('[data-selection]');
  const library = { libraryId: night.libraryId, libraryTitle: night.libraryTitle, folder: night.folder, mediaTitle: night.mediaTitle };
  const chosen = dialog.querySelector('[data-chosen]');
  const query = dialog.querySelector('[data-query]');
  const assistant = () => source.value === 'speaker' && caMusicAssistant(card._hass, player.value);
  let wasAssistant = assistant();
  const showChosen = () => { chosen.textContent = library.mediaTitle || field('mediaId').value || caT('Noch keine Musik gewählt'); };
  selection.textContent = library.libraryTitle || caT('Ordner oder Titel wählen');
  field('mediaId').value = night.mediaId;
  field('mediaType').value = night.mediaType;
  const choose = (item, folder, speaker) => {
    if (speaker) {
      field('mediaId').value = item.media_content_id;
      field('mediaType').value = item.media_content_type || '';
      library.mediaTitle = item.title || '';
      showOptions();
      return;
    }
    library.libraryId = item.media_content_id;
    selection.textContent = library.libraryTitle = item.title || item.media_content_id;
    library.folder = folder;
  };
  const clear = caMediaList(card, { browse, status, list: dialog.querySelector('[data-media-list]') }, {
    fits: caAudioItem, choose, speaker: () => source.value === 'speaker' && player,
  });
  const suggest = caOwnMedia(dialog, card, 'music', { status, choose, reset: clear, chosen: () => library.libraryId });
  const search = () => clear.search(async () => {
    const found = await card._hass.callWS({
      type: 'chatassistant/babyphone_search', station_id: card._stationId,
      entity_id: player.value, query: query.value.trim().slice(0, 200),
    });
    return found.map(({ uri, name, type, artist }) => ({ media_content_id: uri, title: name, media_content_type: type, artist }));
  });
  dialog.querySelector('[data-search]').onclick = search;
  query.onkeydown = e => {
    if (e.key !== 'Enter') return;
    e.preventDefault(); // would start the baby monitor
    void search();
  };
  field('mediaId').oninput = () => { library.mediaTitle = ''; };
  // Endless similar music needs a start that is not already endless.
  function showOptions() {
    showChosen();
    dialog.querySelector('[data-similar]').hidden = !assistant() || field('mediaType').value === 'radio';
  }
  player.onchange = () => {
    // The media of one kind of speaker mean nothing to the other.
    if (caMusicAssistant(card._hass, player.value) !== wasAssistant && player.value) {
      field('mediaId').value = field('mediaType').value = library.mediaTitle = '';
    }
    reset();
  };
  function reset() {
    clear();
    if (player.value) wasAssistant = caMusicAssistant(card._hass, player.value);
    dialog.querySelector('[data-assistant]').hidden = !assistant();
    dialog.querySelector('[data-manual]').hidden = assistant();
    showOptions();
    browse.hidden = source.value === 'sound';
    for (const section of dialog.querySelectorAll('[data-source]')) {
      section.hidden = section.dataset.source !== source.value;
    }
    const song = source.value === 'sound' && Object.hasOwn(CA_SLEEP_SONGS, field('sound').value);
    dialog.querySelector('[data-tone]').hidden = !song;
    // Both the song list and an own folder can be shuffled.
    dialog.querySelector('[data-shuffle]').hidden = source.value !== 'library' && !assistant() && !(song && field('sound').value === 'songs');
    if (source.value === 'library') void suggest();
  }
  source.onchange = field('sound').onchange = reset;
  reset();
  return library;
}

export function caPictureBrowser(dialog, card, night) {
  const scene = dialog.querySelector('[name="scene"]');
  const status = dialog.querySelector('[data-picture-status]');
  const selection = dialog.querySelector('[data-picture-selection]');
  const pictures = { imageId: night.imageId, imageTitle: night.imageTitle, imageFolder: night.imageFolder };
  selection.textContent = pictures.imageTitle || caT('Ordner, Bild oder Video wählen');
  const choose = (item, folder) => {
    pictures.imageId = item.media_content_id;
    selection.textContent = pictures.imageTitle = item.title || item.media_content_id;
    pictures.imageFolder = folder;
  };
  const reset = caMediaList(card, {
    browse: dialog.querySelector('[data-picture-browse]'), status, list: dialog.querySelector('[data-picture-list]'),
  }, { fits: caPictureItem, choose });
  const suggest = caOwnMedia(dialog, card, 'pictures', { status, choose, reset, chosen: () => pictures.imageId });
  scene.onchange = () => {
    reset();
    const own = scene.value === 'own';
    dialog.querySelector('[data-pictures]').hidden = !own;
    if (own) void suggest();
  };
  scene.onchange();
  return pictures;
}

const CA_PICTURE_MS = 30000;

// Own pictures and silent videos as the scene of the screensaver. Whatever
// cannot be shown is skipped, the starry sky stays until the first one loads.
export function caPlayPictures(card, { imageId, imageFolder }, stage) {
  const still = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  let ended = false, timer, items = [], index = 0, misses = 0, shown, shownId;
  const drop = element => {
    if (!element) return;
    element.onended = element.onerror = null;
    element.remove();
    if (element.tagName === 'VIDEO') {
      element.removeAttribute('src');
      element.load();
    }
  };
  const load = async item => {
    // Signed URLs expire, so ask again for every picture.
    const { url, mime_type } = await card._hass.callWS({
      type: 'media_source/resolve_media', media_content_id: item.media_content_id,
    });
    if (ended) return;
    const video = mime_type?.startsWith('video/');
    const element = document.createElement(video ? 'video' : 'img');
    if (video) {
      element.muted = element.playsInline = true;
      element.autoplay = !still;
      element.loop = items.length < 2;
    }
    try {
      await new Promise((resolve, reject) => {
        element[video ? 'onloadeddata' : 'onload'] = resolve;
        element.onerror = reject;
        timer = setTimeout(reject, CA_PICTURE_MS);
        element.src = url.startsWith('/') && card._hass.hassUrl ? card._hass.hassUrl(url) : url;
        if (video) element.load(); // iOS waits for this
      });
    } catch (error) {
      drop(element);
      throw error;
    } finally { clearTimeout(timer); }
    return element;
  };
  const next = async () => {
    clearTimeout(timer);
    try {
      if (index >= items.length) {
        // New files in the folder appear with the next round.
        items = imageFolder ? (await caBrowseMedia(card, imageId)).children.filter(caPictureItem) : [{ media_content_id: imageId }];
        index = 0;
        if (!items.length) throw Error();
      }
      const item = items[index++];
      if (shown && items.length === 1 && item.media_content_id === shownId) {
        timer = setTimeout(next, CA_PICTURE_MS); // still the only one
        return;
      }
      const element = await load(item);
      if (ended) return drop(element);
      misses = 0;
      const old = shown;
      shown = element;
      shownId = item.media_content_id;
      stage.append(element);
      void element.offsetWidth; // start the fade from transparent
      element.className = 'shown';
      if (old) {
        old.onended = null;
        old.className = '';
        setTimeout(() => drop(old), 2500);
      }
      if (items.length < 2 && !imageFolder) return;
      if (items.length > 1 && element.tagName === 'VIDEO' && !still) element.onended = next;
      else timer = setTimeout(next, CA_PICTURE_MS);
    } catch {
      // Try the others at once, then wait for the connection or new files.
      if (!ended) timer = setTimeout(next, ++misses < items.length ? 0 : CA_PICTURE_MS);
    }
  };
  void next();
  return () => {
    ended = true;
    clearTimeout(timer);
    for (const element of [...stage.children]) drop(element);
  };
}

