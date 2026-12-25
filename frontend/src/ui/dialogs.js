import { caFileMeter } from '../audio/voice-message.js';
import { caCopyText } from '../core/chat-format.js';
import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';
import { CA_TOAST_ICONS, caUiStyle } from './bytes.js';

export function caToast(root, message, kind = 'info', timeout = 4500) {
  if (root && root.host && typeof root.host._uiRoot === 'function') {
    root = root.host._uiRoot() || root;
  }
  if (!root) return;
  caUiStyle(root);
  let box = root.querySelector('.ca-toasts');
  if (!box) {
    box = document.createElement('div');
    box.className = 'ca-toasts';
    box.setAttribute('role', 'status');
    box.setAttribute('aria-live', 'polite');
    root.appendChild(box);
  }
  const toast = document.createElement('div');
  toast.className = `ca-toast ${kind}`;
  toast.innerHTML = `<ha-icon icon="${CA_TOAST_ICONS[kind] || CA_TOAST_ICONS.info}"></ha-icon>
    <span></span><button type="button" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
  toast.querySelector('span').textContent = message;
  const close = () => toast.remove();
  toast.querySelector('button').addEventListener('click', close);
  box.appendChild(toast);
  while (box.children.length > 3) box.firstElementChild.remove();
  if (timeout) setTimeout(close, timeout);
  return toast;
}

export function caKeywordsHint() {
  return caT('Nur für dich, nicht für die anderen im Gespräch. Gespeichert nur auf diesem Gerät. Wenn du auswerten lässt, gehen sie an den gewählten KI-Assistenten; ist das ein Cloud-Dienst, verlassen sie das Haus.');
}

/**
 * Modal dialog. Resolves with true/false (confirm), the entered text or the
 * chosen value (prompt with input/options), or null when cancelled.
 */
export function caDialog(root, { title = '', message = '', confirmText = 'OK', cancelText = caT('Abbrechen'),
  danger = false, focusCancel = false, input = null, options = null, choices = null,
  pre = null, image = null, upload = null, wikiPage = null, content = null, onConfirm = null } = {}) {
  return new Promise((resolve) => {
    if (root && root.host && typeof root.host._uiRoot === 'function') {
      root = root.host._uiRoot() || root;
    }
    if (!root) { resolve(null); return; }
    caUiStyle(root);
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog${choices ? ' ca-choice-dialog' : ''}" role="dialog" aria-modal="true" aria-label="${caEscape(title || caT('Dialog'))}" tabindex="-1"${input?.multiline ? ' data-multiline' : ''}>
      ${title ? `<h3>${caEscape(title)}</h3>` : ''}
      ${message ? `<p>${caEscape(message)}</p>` : ''}
      ${upload ? caFileMeter(upload.size, upload.limit) : ''}
      ${pre !== null ? `<pre class="ca-dialog-pre" tabindex="0">${caEscape(pre)}</pre>` : ''}
      ${image ? `<img class="ca-dialog-img" src="${caEscape(image)}" alt="${caEscape(title || caT('Bild'))}" />` : ''}
      ${options ? `<select>${options.map((o) => `<option value="${caEscape(o.value)}"${o.selected ? ' selected' : ''}>${caEscape(o.label)}</option>`).join('')}</select>` : ''}
      ${choices ? `<input type="search" aria-label="${caEscape(choices.search)}" placeholder="${caEscape(choices.search)}">
        <div class="ca-choice-list" role="group" aria-label="${caEscape(choices.label)}"></div>
        <p class="ca-choice-empty" role="status" hidden>${caEscape(choices.empty)}</p>` : ''}
      ${input?.multiline
        ? `<textarea rows="4" aria-label="${caEscape(input.label)}" maxlength="${input.maxLength}"></textarea>`
        : (input ? `<input type="${caEscape(input.type || 'text')}" placeholder="${caEscape(input.placeholder || '')}" value="${caEscape(input.value || '')}"${input.label ? ` aria-label="${caEscape(input.label)}"` : ''}${input.maxLength ? ` maxlength="${input.maxLength}"` : ''} />` : '')}
      <div class="ca-dialog-actions">
        ${wikiPage ? `<a class="ca-btn-text" href="https://github.com/nukleuz80/ha_chatassistant/wiki/${caEscape(wikiPage)}" target="_blank" rel="noopener noreferrer">${caT('Mehr dazu')}</a>` : ''}
        ${input?.copy ? `<button type="button" class="ca-btn-text" data-copy>${caT('Kopieren')}</button>` : ''}
        ${cancelText ? `<button type="button" class="ca-btn-text" data-act="cancel">${caEscape(cancelText)}</button>` : ''}
        <button type="button" class="ca-btn-filled ${danger ? 'danger' : ''}" data-act="ok">${caEscape(confirmText)}</button>
      </div></div>`;
    const field = input?.multiline ? back.querySelector('textarea')
      : (back.querySelector('input') || back.querySelector('select'));
    const confirm = back.querySelector('[data-act="ok"]');
    if (content) back.querySelector('.ca-dialog-actions').before(content);
    if (input?.copy) {
      field.rows = 12;
      field.spellcheck = false;
      back.querySelector('[data-copy]').onclick = async () => {
        const ok = await caCopyText(field.value);
        if (!ok) field.select();
        caToast(root, ok ? caT('Kopiert.') : caT('Kopieren wird von diesem Browser blockiert.'), ok ? 'success' : 'error');
      };
    }
    let selected = null;
    if (choices) {
      const list = back.querySelector('.ca-choice-list');
      const empty = back.querySelector('.ca-choice-empty');
      const buttons = choices.items.map(({ label, detail }, index) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.setAttribute('aria-pressed', 'false');
        button.innerHTML = `<span>${caEscape(label)}</span><small>${caEscape(detail)}</small>`;
        button.addEventListener('click', () => {
          if (selected !== null) buttons[selected].setAttribute('aria-pressed', 'false');
          selected = index;
          button.setAttribute('aria-pressed', 'true');
          confirm.disabled = false;
        });
        list.appendChild(button);
        return button;
      });
      const filter = () => {
        const terms = field.value.trim().toLocaleLowerCase().split(/\s+/);
        buttons.forEach((button, index) => {
          const label = choices.items[index].label.toLocaleLowerCase();
          button.hidden = !terms.every((term) => label.includes(term));
        });
        if (selected !== null && buttons[selected].hidden) {
          buttons[selected].setAttribute('aria-pressed', 'false');
          selected = null;
        }
        confirm.disabled = selected === null;
        empty.hidden = buttons.some((button) => !button.hidden);
      };
      field.addEventListener('input', filter);
      filter();
    }
    if (input?.multiline || input?.required) {
      if (input.multiline) field.value = input.value || '';
      const validate = () => {
        const value = field.value.trim();
        confirm.disabled = input.pattern ? !input.pattern.test(value) : !input.allowEmpty && !value;
      };
      field.addEventListener('input', validate);
      validate();
    }
    const finish = (ok) => {
      back.remove();
      if (!ok) resolve(input || options || choices ? null : false);
      else if (choices) resolve(selected);
      else if (field) resolve(field.value.trim());
      else resolve(true);
    };
    back.addEventListener('click', (ev) => {
      if (ev.target === back) finish(false);
      const act = ev.target.closest('[data-act]');
      if (act === confirm && onConfirm) onConfirm(field.value);
      else if (act) finish(act.dataset.act === 'ok');
    });
    const trapFocus = input?.multiline || input?.label || focusCancel || choices || wikiPage || content;
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.preventDefault(); // a native dialog around this one stays open
        if (trapFocus) ev.stopPropagation();
        finish(false);
      }
      if (trapFocus && ev.key === 'Tab') {
        const enabled = [...back.querySelectorAll('a[href], textarea, input, select, button:not(:disabled):not([hidden])')];
        const boundary = ev.shiftKey ? enabled[0] : enabled.at(-1);
        if (ev.target === boundary) {
          ev.preventDefault();
          (ev.shiftKey ? enabled.at(-1) : enabled[0]).focus();
        }
      }
      if (ev.key === 'Enter' && !onConfirm && !focusCancel && !choices && !wikiPage && !ev.isComposing && ev.target.tagName !== 'BUTTON'
        && !confirm.disabled && (!input?.multiline || ev.ctrlKey || ev.metaKey)) {
        if (input?.multiline) ev.preventDefault();
        finish(true);
      }
    });
    root.appendChild(back);
    const initialFocus = content?.querySelector('button:enabled')
      || (focusCancel && back.querySelector('[data-act="cancel"]'));
    (initialFocus || (input || choices ? field : options ? back.querySelector('.ca-dialog') : confirm)).focus();
  });
}

