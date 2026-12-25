  _renderShell() {
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block;
          --ca-sub: color-mix(in srgb, var(--secondary-text-color) 80%, var(--primary-text-color));
          /* Accent and status colours as text or filled buttons, readable on light
             and dark themes (WCAG AA, D10) */
          --ca-primary-text: color-mix(in srgb, var(--primary-color, #3b82f6) 60%, var(--primary-text-color, #888));
          --ca-primary-fill: color-mix(in srgb, var(--primary-color, #3b82f6) 70%, #000);
        }
        .wrap { position: relative; display: flex; height: var(--ca-messenger-height, min(72vh, 640px)); min-height: 360px;
          border-radius: var(--ca-r-md); overflow: hidden; border: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); color: var(--primary-text-color); font-size: var(--ca-fs-md); }
        .list-pane { display: flex; flex-direction: column; width: 100%; min-width: 0; }
        .chat-pane { display: none; flex-direction: column; flex: 1; min-width: 0; background: var(--secondary-background-color, rgba(127,127,127,.06)); }
        .wrap[data-mode="chat"] .list-pane { display: none; }
        .wrap[data-mode="chat"] .chat-pane { display: flex; }
        :host([wide]) .list-pane { display: flex !important; width: 340px; flex: none; border-right: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        :host([wide]) .chat-pane { display: flex !important; }
        :host([wide]) .back { display: none; }
        .list-head { display: flex; gap: 8px; padding: 10px; }
        .local-chats, .global-search, .g-content { display: flex; flex: 1; min-height: 0; flex-direction: column; }
        .local-chats[hidden], .global-search[hidden], .global-close[hidden], .global-more[hidden],
        .g-tab[hidden], .g-body[hidden], .g-info[hidden] { display: none; }
        .global-bar { display: flex; gap: 4px; padding: 10px 10px 0; }
        .global-input, .global-bar .icon-btn { min-height: 48px; }
        .global-input::-webkit-search-cancel-button { display: none; }
        .global-close { min-width: 48px; }
        .global-results { flex: 1; overflow: auto; }
        .global-hit { display: block; width: 100%; min-height: 48px; border: 0; background: none;
          color: inherit; text-align: start; font: inherit; }
        .global-hit .name { min-width: 0; }
        .global-hit .hit-text { overflow-wrap: anywhere; }
        .global-hit mark { background: color-mix(in srgb, var(--primary-color) 25%, var(--card-background-color)); color: var(--primary-text-color); }
        .search, .global-input { flex: 1; min-width: 0; padding: 9px 12px; border-radius: var(--ca-r-lg); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
          background: var(--secondary-background-color, transparent); color: inherit; font: inherit; }
        .icon-btn { min-width: 40px; min-height: 40px; border: none; border-radius: 50%; background: transparent; color: inherit; font-size: var(--ca-fs-lg); cursor: pointer; }
        .icon-btn:hover { background: rgba(127,127,127,.15); }
        .new-group { min-width: 48px; min-height: 48px; }
        .status { padding: 0 12px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .status div { padding: 4px 0; }
        .pair { margin: 6px 0; padding: 12px; border-radius: var(--ca-r-md); background: rgba(127,127,127,.1); color: var(--primary-text-color); font-size: var(--ca-fs-sm); text-align: center; }
        .pair img.qr { display: block; margin: 10px auto 0; width: min(260px, 80%); background: #fff; padding: 8px; border-radius: var(--ca-r-sm); image-rendering: pixelated; }
        .chat-list { flex: 1; overflow-y: auto; }
        .chat { display: flex; gap: 10px; align-items: center; padding: 10px 12px; cursor: pointer; min-height: 56px; }
        .chat:hover { background: rgba(127,127,127,.08); }
        .chat.active { background: rgba(127,127,127,.16); }
        .avatar { position: relative; flex: none; width: 46px; height: 46px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
          color: #fff; font-weight: 600; font-size: var(--ca-fs-md); }
        .avatar .chat-avatar-photo { position: absolute; inset: 0; width: 100%; height: 100%; border-radius: inherit; object-fit: cover; }
        .avatar .chat-avatar-photo[src] { background: inherit; }
        .avatar .badge { position: absolute; right: -3px; bottom: -3px; width: 18px; height: 18px; border-radius: 50%; font-size: 10px;
          display: flex; align-items: center; justify-content: center; border: 2px solid var(--card-background-color, #1c1c1c); }
        .chat-main { flex: 1; min-width: 0; }
        /* Keyboard focus: the whole chat row lights up (D10) */
        [role="button"]:focus-visible { outline: 2px solid var(--ca-primary-text, var(--primary-color)); outline-offset: 2px; }
        .chat-main:focus-visible { outline: none; }
        .chat:has(> .chat-main:focus-visible) { outline: 2px solid var(--ca-primary-text, var(--primary-color)); outline-offset: -2px; }
        .row { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }
        .name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .time { flex: none; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .time.unread { color: var(--ca-primary-text, var(--primary-color)); font-weight: 600; }
        .preview { font-size: var(--ca-fs-sm); color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .preview.typing { color: var(--ca-primary-text, var(--primary-color)); }
        .count { flex: none; min-width: 20px; height: 20px; padding: 0 6px; border-radius: var(--ca-r-md); background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff);
          font-size: var(--ca-fs-xs); font-weight: 600; display: flex; align-items: center; justify-content: center; }
        .count.muted { background: var(--disabled-text-color, #888); }
        .chat-head { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); min-height: 56px; }
        .chat-head .avatar { width: 38px; height: 38px; font-size: var(--ca-fs-sm); }
        .chat-head .sub { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .chat-head .icon-btn { min-width: 48px; min-height: 48px; }
        .info-toggle { display: flex; align-items: center; gap: 10px; min-height: 48px; flex: 1; min-width: 0;
          background: none; border: 0; padding: 0; text-align: start; color: inherit; font: inherit; cursor: pointer; }
        .info-toggle .name, .info-toggle .sub { display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
        .selection-bar:not([hidden]) { display: flex; align-items: center; padding-inline: 10px; }
        .selection-bar span { flex: 1; }
        .selection-bar .icon-btn { min-width: 48px; min-height: 48px; }
        .selection-bar button:disabled { opacity: .4; cursor: default; }
        .msgs .msg[aria-checked] { cursor: pointer; min-height: 44px; min-width: 44px; }
        .msgs .msg[aria-checked="true"] { outline: 3px solid var(--primary-color); outline-offset: -2px; }
        .msgs .msg[aria-checked="true"]::before { content: '✓'; font-weight: bold; margin-inline-end: 6px; }
        .msgs:has(.msg[aria-checked]) .msg-actions { display: none; }
        .msgs .msg[aria-checked]:focus-visible { box-shadow: 0 0 0 3px var(--primary-text-color); }
        .msgs { flex: 1; overflow-y: auto; padding: 12px 10px; display: flex; flex-direction: column; gap: 3px; }
        .day { align-self: center; margin: 10px 0 6px; padding: 3px 10px; border-radius: var(--ca-r-md); font-size: var(--ca-fs-xs);
          background: rgba(127,127,127,.18); color: var(--ca-sub, var(--secondary-text-color)); }
        .msg { flex: none; box-sizing: border-box; min-height: 44px; max-width: min(78%, 520px, 100% - 44px); padding: 6px 10px 4px; border-radius: var(--ca-r-md); line-height: 1.35; word-wrap: break-word; overflow-wrap: anywhere;
          background: var(--card-background-color, #2a2a2a); align-self: flex-start; box-shadow: 0 1px 1px rgba(0,0,0,.12); }
        .msg.out { align-self: flex-end; background: color-mix(in srgb, var(--primary-color) 22%, var(--card-background-color, #2a2a2a)); }
        .msg.mentioned-me { border-left: 3px solid var(--primary-color); background: color-mix(in srgb, var(--primary-color) 14%, var(--card-background-color, #2a2a2a)); }
        .msg.sticker-message { background: transparent; box-shadow: none; }
        .msg img.photo.msg-sticker { max-width: min(100%, 160px); max-height: 160px; object-fit: contain; }
        .msg video.msg-gif { display: block; max-width: 100%; max-height: 320px; border-radius: var(--ca-r-sm); }
        .msg .sticker-download { min-height: 48px; }
        .msg-contact strong, .msg-contact li { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
        .msg-contact ul { list-style: none; margin: 4px 0; padding: 0; display: grid; gap: 4px; }
        .msg-contact li { justify-content: space-between; }
        .contact-call, .poll-submit { display: inline-flex; align-items: center; justify-content: center; gap: 6px;
          min-height: 48px; padding: 0 10px; border-radius: var(--ca-r-md); border: 1px solid var(--divider-color);
          background: var(--card-background-color); color: var(--ca-primary-text, var(--primary-color)); font: inherit; cursor: pointer; }
        .contact-call[hidden] { display: none; }
        .msg-poll { width: min(240px, 100%); }
        .poll-summary, .poll-option small { font-size: var(--ca-fs-xs); color: var(--secondary-text-color); }
        .poll-options { display: grid; gap: 4px; margin-top: 6px; }
        .poll-option { box-sizing: border-box; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 8px;
          align-items: center; min-height: 48px; padding: 6px 8px; border: 1px solid var(--divider-color);
          border-radius: var(--ca-r-sm); background: var(--card-background-color); color: var(--primary-text-color);
          font: inherit; text-align: start; overflow-wrap: anywhere; }
        button.poll-option { cursor: pointer; }
        .poll-option[aria-pressed="true"] { border-color: var(--primary-color);
          background: color-mix(in srgb, var(--primary-color) 16%, var(--card-background-color)); }
        .poll-options [aria-disabled="true"] { cursor: default; }
        .poll-submit[aria-disabled="true"] { opacity: .6; }
        .poll-bar { grid-column: 1 / -1; height: 4px; background: var(--divider-color); border-radius: 4px; overflow: hidden; }
        .poll-bar span { display: block; height: 100%; background: var(--primary-color); }
        :is(.contact-call, .poll-option, .poll-submit, .attach-opt):focus-visible {
          outline: 2px solid var(--primary-color); outline-offset: -2px; }
        .mention { font-weight: 600; color: var(--ca-primary-text, var(--primary-color)); }
        .mention.me { background: color-mix(in srgb, var(--primary-color) 24%, transparent); padding: 0 3px; border-radius: var(--ca-r-sm); }
        .mention-at { flex: none; padding: 0 6px; border-radius: var(--ca-r-md); background: color-mix(in srgb, var(--primary-color) 22%, transparent); color: var(--ca-primary-text, var(--primary-color)); font-size: var(--ca-fs-xs); font-weight: 700; }
        .loc-card .loc-head { display: flex; align-items: center; gap: 6px; font-weight: 600; }
        .loc-card .loc-zone { display: inline-flex; align-items: center; gap: 4px; font-size: var(--ca-fs-xs); color: var(--ca-primary-text, var(--primary-color)); }
        .mention-pop, .attach-pop { position: absolute; left: 10px; right: 10px; bottom: 64px; z-index: 9; max-height: 220px; overflow-y: auto; padding: 6px; border-radius: var(--ca-r-md); background: var(--card-background-color, #222); border: 1px solid var(--divider-color, rgba(127,127,127,.25)); box-shadow: 0 6px 20px rgba(0,0,0,.35); }
        .mention-pop[hidden], .attach-pop[hidden] { display: none; }
        .mention-opt, .attach-opt { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 0 10px; border: none; border-radius: var(--ca-r-sm); background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
        .attach-opt { min-height: 48px; }
        .mention-opt:hover, .mention-opt.on, .attach-opt:hover { background: rgba(127,127,127,.16); }
        .chat-filters { display: flex; gap: 6px; padding: 0 10px 8px; overflow-x: auto; }
        .chat-filter { flex: none; min-height: 34px; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: inherit; font: inherit; font-size: var(--ca-fs-xs); cursor: pointer; }
        .chat-filter.on { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); border-color: transparent; font-weight: 600; }
        .preview-draft { color: var(--ca-primary-text); font-weight: 600; }
        .msg-star { margin-right: 4px; font-size: 0.72rem; }
        .starred-item { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.16)); cursor: pointer; }
        .starred-item:hover { background: rgba(127,127,127,.1); }
        .starred-main { flex: 1; min-width: 0; }
        .starred-head { display: flex; justify-content: space-between; gap: 8px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .starred-chat { font-weight: 600; color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .starred-text { margin-top: 2px; font-size: var(--ca-fs-sm); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .starred-more { display: block; width: calc(100% - 20px); margin: 8px 10px; min-height: 40px; border-radius: var(--ca-r-md); border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: inherit; font: inherit; cursor: pointer; }
        .starred-copy { margin: 8px 10px; padding: 10px 12px; border-radius: var(--ca-r-md); background: var(--secondary-background-color, rgba(127,127,127,.14)); border: 1px solid var(--divider-color, rgba(127,127,127,.28)); }
        .starred-copy-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); margin-bottom: 6px; }
        .starred-copy-body { white-space: pre-wrap; word-break: break-word; font-size: var(--ca-fs-sm); }
        .emoji-pop { position: absolute; left: 10px; right: 10px; bottom: 64px; z-index: 9; padding: 8px; border-radius: var(--ca-r-md); background: var(--card-background-color, #222); border: 1px solid var(--divider-color, rgba(127,127,127,.25)); box-shadow: 0 6px 20px rgba(0,0,0,.35); }
        .emoji-pop[hidden] { display: none; }
        .emoji-head { display: flex; gap: 6px; margin-bottom: 6px; }
        .emoji-search { flex: 1; min-width: 0; padding: 6px 10px; border-radius: var(--ca-r-md); border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: var(--secondary-background-color, transparent); color: inherit; font: inherit; font-size: var(--ca-fs-sm); }
        .emoji-cats { display: flex; gap: 4px; margin-bottom: 6px; overflow-x: auto; }
        .emoji-cat { min-width: 36px; min-height: 34px; border: none; border-radius: var(--ca-r-sm); background: transparent; color: inherit; cursor: pointer; font-size: 1.05rem; }
        .emoji-cat.on { background: rgba(127,127,127,.22); }
        .emoji-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(40px, 1fr)); gap: 4px; max-height: 170px; overflow-y: auto; }
        .emoji-item { min-width: 40px; min-height: 40px; border: none; border-radius: var(--ca-r-sm); background: transparent; cursor: pointer; font-size: 1.25rem; }
        .emoji-item:hover { background: rgba(127,127,127,.16); }
        .msg .sender { font-size: var(--ca-fs-xs); font-weight: 600; margin-bottom: 2px; }
        .msg .meta { float: right; margin: 4px 0 0 10px; font-size: 0.7rem; color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; }
        .msg .meta .read { color: var(--ca-primary-text, var(--primary-color)); }
        .msg a { color: var(--ca-primary-text, var(--primary-color)); }
        .msg img.photo { display: block; max-width: 100%; max-height: 320px; border-radius: var(--ca-r-sm); margin: 2px 0 4px; min-height: 60px; min-width: 80px;
          background: rgba(127,127,127,.15); cursor: zoom-in; }
        .msg .media { font-size: var(--ca-fs-sm); color: var(--ca-sub, var(--secondary-text-color)); }
        .msg a.preview { display: flex; flex-direction: column; gap: 2px; margin: 6px 0 2px; padding: 6px 8px; border-left: 3px solid var(--primary-color);
          border-radius: var(--ca-r-sm); background: rgba(127,127,127,.12); color: inherit; text-decoration: none; overflow: hidden; }
        .msg a.preview:hover { background: rgba(127,127,127,.2); }
        .preview-desc { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
        .link-preview { box-sizing: border-box; display: flex; align-items: center; gap: 8px; min-height: 44px; margin: 6px 0 2px;
          padding: 6px 8px; border-inline-start: 3px solid var(--primary-color); border-radius: var(--ca-r-sm);
          background: var(--secondary-background-color); color: var(--primary-text-color); text-decoration: none; }
        .link-preview:hover { background: var(--card-background-color); }
        .link-preview:focus-visible, .dismiss-link-preview:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
        .link-preview img { width: 44px; height: 44px; flex: none; object-fit: cover; border-radius: var(--ca-r-sm); }
        .link-preview-text { display: flex; flex-direction: column; min-width: 0; gap: 2px; }
        .link-preview-title, .link-preview-site { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .link-preview-title { font-size: var(--ca-fs-sm); }
        .link-preview-site { font-size: var(--ca-fs-xs); color: var(--secondary-text-color); }
        .link-preview .preview-desc { -webkit-line-clamp: 2; overflow-wrap: anywhere; }
        .draft-link-preview { display: flex; align-items: center; gap: 8px; padding: 0 10px 8px; background: var(--card-background-color); }
        .draft-link-preview[hidden] { display: none; }
        .draft-link-content { flex: 1; min-width: 0; }
        .draft-link-preview .link-preview { margin: 0; }
        .draft-link-preview .dismiss-link-preview { width: 44px; height: 44px; flex: none; }
        .composer { display: flex; align-items: flex-end; gap: 8px; padding: 8px 10px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); }
        textarea:focus { outline: none; border-color: var(--primary-color); }
        @media (pointer: coarse) { textarea, .msg-search { font-size: 16px; } }
        textarea { flex: 1; resize: none; min-height: 44px; box-sizing: border-box; max-height: 140px; padding: 11px 14px; border-radius: var(--ca-r-lg); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
          background: var(--secondary-background-color, transparent); color: inherit; font: inherit; line-height: 1.3; }
        .send { width: 44px; height: 44px; border: none; border-radius: 50%; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff);
          font-size: var(--ca-fs-lg); cursor: pointer; flex: none; }
        .send:disabled { opacity: .5; }
        .empty { flex: 1; display: flex; align-items: center; justify-content: center; color: var(--ca-sub, var(--secondary-text-color)); padding: 20px; text-align: center; }
        .hint { padding: 24px 16px; text-align: center; color: var(--ca-sub, var(--secondary-text-color)); font-size: var(--ca-fs-sm); }
        div.ca-toasts { bottom: 88px; } /* above the message field */
        .msgs[data-loading]::before { content: '…'; align-self: center; color: var(--ca-sub, var(--secondary-text-color)); }
        .chat-pane { position: relative; }
        .chat-head .head-main { flex: 1; min-width: 0; }
        .search-bar { display: flex; gap: 6px; align-items: center; padding: 6px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); }
        .search-bar[hidden], .results[hidden], .msgs[hidden], .reply-bar[hidden], .attach-bar[hidden], .rec-bar[hidden], .to-latest[hidden] { display: none !important; }
        .msg-search { flex: 1; min-width: 0; padding: 8px 12px; border-radius: var(--ca-r-lg); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
          background: var(--secondary-background-color, transparent); color: inherit; font: inherit; }
        .results { flex: 1; overflow-y: auto; }
        .hits-count { padding: 8px 12px 4px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .hit { padding: 8px 12px; cursor: pointer; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.12)); }
        .hit:hover { background: rgba(127,127,127,.08); }
        .hit-text { font-size: var(--ca-fs-sm); color: var(--ca-sub, var(--secondary-text-color)); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        mark { background: color-mix(in srgb, var(--primary-color) 35%, transparent); color: inherit; border-radius: var(--ca-r-sm); }
        .hint.small { padding: 10px 16px; font-size: var(--ca-fs-xs); }
        .msg { position: relative; }
        .msg.flash { animation: ca-flash 1.6s ease-out; }
        @keyframes ca-flash { 0%, 40% { box-shadow: 0 0 0 3px var(--primary-color); } 100% { box-shadow: 0 1px 1px rgba(0,0,0,.12); } }
        .reader-bar { position: absolute; z-index: 6; left: 50%; bottom: 76px; transform: translateX(-50%); display: flex; align-items: center; gap: 2px;
          max-width: calc(100% - 24px); padding: 2px 4px 2px 12px; border-radius: 999px; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff);
          box-shadow: 0 4px 14px rgba(0,0,0,.3); font-size: var(--ca-fs-sm); }
        .reader-bar[hidden] { display: none; }
        .list-pane { position: relative; }
        .read-pop { position: absolute; z-index: 7; top: 56px; right: 10px; min-width: 210px; padding: 6px; border-radius: var(--ca-r-md);
          background: var(--card-background-color, #222); box-shadow: 0 6px 20px rgba(0,0,0,.35); border: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .read-pop[hidden] { display: none; }
        .read-pop-title { padding: 4px 8px 6px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .read-opt { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 0 10px; border: none; border-radius: var(--ca-r-sm);
          background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
        .read-opt:hover, .read-opt.on { background: rgba(127,127,127,.15); }
        .read-opt.on { color: var(--ca-primary-text, var(--primary-color)); font-weight: 600; }
        .reader-bar > ha-icon { --mdc-icon-size: 18px; flex: none; }
        .reader-label { padding: 0 6px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
        .reader-bar .icon-btn { min-width: 40px; min-height: 40px; color: inherit; }
        .chat .read-chat { flex: none; align-self: center; min-width: 40px; min-height: 40px; color: var(--ca-sub, var(--secondary-text-color)); }
        .chat.reading { box-shadow: inset 3px 0 0 var(--primary-color); }
        .msg.reading { box-shadow: 0 0 0 2px var(--primary-color); }
        .msg .msg-actions { position: absolute; top: 50%; transform: translateY(-50%); width: 44px; height: 44px;
          display: inline-flex; align-items: center; justify-content: center; padding: 0; border: none; border-radius: 50%;
          cursor: pointer; --mdc-icon-size: 22px; background: transparent; color: var(--ca-sub, var(--secondary-text-color)); }
        .msg:not(.out) .msg-actions { left: 100%; }
        .msg.out .msg-actions { right: 100%; }
        .msg .msg-actions:hover, .msg .msg-actions:focus-visible, .msg .msg-actions[aria-expanded="true"] {
          background: var(--card-background-color); color: var(--ca-primary-text, var(--primary-color)); }
        .msg .msg-actions:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
        @media (pointer: coarse) {
          .msg { -webkit-touch-callout: none; -webkit-user-select: none; user-select: none; }
        }
        .album { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr));
          gap: 3px; width: min(100%, 480px); align-self: flex-start; }
        .album.out { align-self: flex-end; }
        .album .msg { box-sizing: border-box; min-width: 0; max-width: none; padding: 5px; align-self: stretch; }
        .album .msg:not(.out) { margin-right: 44px; }
        .album .msg.out { margin-left: 44px; }
        .album-photo { display: block; padding: 0; border: 0; background: transparent; cursor: pointer; min-width: 44px; min-height: 44px; max-width: 100%; }
        .album .album-photo, .album .msg img.photo { width: 100%; }
        .album .msg img.photo { aspect-ratio: 1; object-fit: cover; min-width: 44px; }
        .album .msg:focus-visible, .album button:focus-visible, .album-photo:focus-visible { outline: 2px solid var(--primary-color); }
        .msg-menu { position: absolute; inset: 0; z-index: 8; background: rgba(0,0,0,.18); }
        .msg-menu[hidden] { display: none; }
        .msg-menu-box { position: absolute; max-width: calc(100% - 24px); display: flex; flex-direction: column; min-width: 190px; padding: 6px; border-radius: var(--ca-r-md);
          max-height: calc(100% - 16px); overflow-y: auto; box-sizing: border-box;
          background: var(--card-background-color, #222); box-shadow: 0 6px 20px rgba(0,0,0,.35); border: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .msg-menu-box button { display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 0 12px; border: none; border-radius: var(--ca-r-sm);
          background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
        .msg-menu-box button:hover, .msg-menu-box button:focus-visible { background: rgba(127,127,127,.15); }
        .msg-link { display: contents; }
        .edited { color: var(--secondary-text-color); margin-inline-end: 4px; }
        .msg.deleted .msg-text { color: var(--secondary-text-color); font-style: italic; }
        .msg-reaction-picker { display: flex; flex-wrap: wrap; }
        .msg-reaction-picker button { justify-content: center; min-width: 44px; min-height: 44px; padding: 0; font-size: 1.15rem; }
        .msg-reaction-picker button[aria-checked="true"],
        .msg-reaction.mine { border-color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 18%, var(--card-background-color)); }
        .msg-reactions { display: flex; flex-wrap: wrap; gap: 4px; clear: both; margin-top: 4px; }
        .msg-reactions:empty { display: none; }
        .msg-reaction { display: inline-flex; gap: 4px; justify-content: center; align-items: center; max-width: 100%;
          padding: 2px 6px; border: 1px solid var(--divider-color); border-radius: var(--ca-r-md);
          background: var(--card-background-color); color: var(--primary-text-color); font: inherit; }
        button.msg-reaction { min-width: 44px; min-height: 44px; cursor: pointer; }
        .msg-reaction-count { color: var(--secondary-text-color); font-size: var(--ca-fs-xs); }
        .msg-reaction-info { display: none; position: absolute; z-index: 1; bottom: calc(100% + 4px);
          left: 0; max-width: 100%; padding: 4px 8px; border: 1px solid var(--divider-color); border-radius: var(--ca-r-sm);
          background: var(--card-background-color); color: var(--primary-text-color); font-size: var(--ca-fs-xs); }
        .msg.out .msg-reaction-info { left: auto; right: 0; }
        @media (pointer: coarse) {
          .msg-reaction { min-width: 44px; min-height: 44px; }
          .msg-reaction:focus + .msg-reaction-info { display: block; }
        }
        .msg.pressing { transform: scale(.98); box-shadow: 0 0 0 2px var(--primary-color); transition: transform .12s; }
        .quote { margin: 2px 0 4px; padding: 4px 8px; border-left: 3px solid var(--primary-color); border-radius: var(--ca-r-sm); background: rgba(127,127,127,.14);
          font-size: var(--ca-fs-xs); cursor: pointer; display: flex; flex-direction: column; overflow: hidden; }
        .quote strong { color: var(--ca-primary-text, var(--primary-color)); font-size: var(--ca-fs-xs); }
        .quote span { color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .msg .play { display: flex; align-items: center; gap: 6px; margin: 2px 0 4px; padding: 8px 12px; min-height: 44px; border: none; border-radius: var(--ca-r-lg); cursor: pointer;
          background: rgba(127,127,127,.18); color: inherit; font: inherit; font-size: var(--ca-fs-sm); }
        .msg .translation { margin: 4px 0 2px; padding: 6px 10px; border-left: 3px solid var(--accent-color, var(--primary-color)); border-radius: 4px 10px 10px 4px;
          background: color-mix(in srgb, var(--accent-color, var(--primary-color)) 8%, transparent); white-space: pre-wrap; overflow-wrap: anywhere; }
        .msg .translation .tl-lang { font-size: 0.75em; font-weight: 700; opacity: 0.7; margin-right: 2px; }
        .msg .translation.pending, .msg .translation.empty, .msg .translation.error { font-style: italic; color: var(--ca-sub, var(--secondary-text-color)); }
        .msg .tl-slot:empty { display: none; }
        .msg .transcript { margin: 2px 0 4px; padding: 6px 10px; border-left: 3px solid var(--primary-color); border-radius: 4px 10px 10px 4px;
          background: rgba(127,127,127,.10); font-size: var(--ca-fs-sm); line-height: 1.35; white-space: pre-wrap; word-break: break-word; }
        .msg .transcript.pending, .msg .transcript.empty { font-style: italic; color: var(--ca-sub, var(--secondary-text-color)); }
        .msg .transcript.error { color: var(--error-color, #db4437); display: flex; align-items: center; gap: 6px; }
        .msg audio.audio { display: block; width: min(280px, 62vw, 100%); height: 44px; margin: 2px 0 4px; }
        .msg video.video { display: block; max-width: 100%; max-height: 360px; border-radius: var(--ca-r-sm); margin: 2px 0 4px; background: #000; }
        .msg a.file { display: flex; align-items: center; gap: 8px; margin: 2px 0 4px; padding: 8px 10px; border-radius: var(--ca-r-sm); background: rgba(127,127,127,.14);
          color: inherit; text-decoration: none; cursor: pointer; }
        .msg a.file small { color: var(--ca-sub, var(--secondary-text-color)); }
        .sched-bar { border-top: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .sched-head { display: flex; align-items: center; gap: 8px; width: 100%; padding: 8px 12px; min-height: 40px; border: none; background: none; color: var(--primary-text-color); font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
        .sched-head span { flex: 1; min-width: 0; }
        .sched-head ha-icon { --mdc-icon-size: 18px; color: var(--ca-sub, var(--secondary-text-color)); }
        .sched-fail { color: var(--error-color, #db4437); }
        .sched-list { display: flex; flex-direction: column; gap: 4px; padding: 0 10px 8px; max-height: 180px; overflow-y: auto; }
        .sched-item { display: flex; align-items: center; gap: 4px; padding: 6px 8px; border-radius: 10px; background: color-mix(in srgb, var(--primary-color) 8%, transparent); }
        .sched-item.failed { background: color-mix(in srgb, var(--error-color, #db4437) 10%, transparent); }
        .sched-main { flex: 1; min-width: 0; }
        .sched-when { font-size: .74rem; color: var(--ca-sub, var(--secondary-text-color)); }
        .sched-item.failed .sched-when { color: var(--error-color, #db4437); }
        .sched-text { font-size: .86rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .sched-pop { padding: 10px 12px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.25)); background: var(--card-background-color, #fff); }
        .sched-pop-title { font-size: .8rem; font-weight: 600; color: var(--ca-sub, var(--secondary-text-color)); margin-bottom: 8px; }
        .sched-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
        .sched-chip { border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: none; color: var(--primary-text-color); border-radius: 999px; padding: 6px 12px; min-height: 34px; font: inherit; font-size: .82rem; cursor: pointer; }
        .sched-chip:hover, .sched-chip:focus-visible { border-color: var(--primary-color); color: var(--ca-primary-text, var(--primary-color)); }
        .sched-row { display: flex; align-items: center; gap: 8px; }
        .sched-input { flex: 1; min-width: 0; min-height: 38px; padding: 4px 8px; border-radius: 10px; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: none; color: var(--primary-text-color); font: inherit; color-scheme: light dark; }
        .sched-ok { border: none; border-radius: 999px; padding: 8px 16px; min-height: 38px; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); font: inherit; font-weight: 600; cursor: pointer; }
        .reply-bar, .attach-bar, .rec-bar { display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); }
        .bar-text { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: var(--ca-fs-xs); border-left: 3px solid var(--primary-color); padding-left: 8px; }
        .bar-text strong { color: var(--ca-primary-text, var(--primary-color)); }
        .bar-text span { color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .attach-bar .thumb { width: 44px; height: 44px; object-fit: cover; border-radius: var(--ca-r-sm); }
        .attach-bar .file-icon { font-size: 1.4rem; }
        .rec-bar .rec-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--ca-green); animation: ca-blink 1s infinite; }
        @keyframes ca-blink { 50% { opacity: .2; } }
        .rec-bar .rec-time { flex: 1; font-variant-numeric: tabular-nums; }
        .rec-bar .rec-send { width: 44px; height: 44px; border: none; border-radius: 50%; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); font-size: var(--ca-fs-lg); cursor: pointer; }
        .composer.recording { display: none !important; }
        .composer .attach { flex: none; min-width: 48px; min-height: 48px; }
        .composer .attach[hidden] { display: none; }
        .messenger-dialog { box-sizing: border-box; width: min(420px, calc(100% - 24px)); max-height: 90dvh;
          padding: 0; border: 1px solid var(--divider-color); border-radius: var(--ca-r-lg);
          background: var(--card-background-color); color: var(--primary-text-color); }
        .messenger-dialog::backdrop { background: rgba(0, 0, 0, .5); }
        .messenger-dialog .ca-dialog { box-sizing: border-box; width: 100%; box-shadow: none; }
        .rich-attachment :is(fieldset, .contact-manual, .poll-fields) { display: grid; gap: 10px; }
        .messenger-dialog fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
        .messenger-dialog label { display: grid; gap: 4px; min-width: 0; }
        .rich-attachment .poll-field { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px; align-items: end; }
        .rich-attachment .poll-field:has(button[hidden]) { grid-template-columns: minmax(0, 1fr); }
        .rich-attachment .poll-field button { min-width: 48px; }
        .messenger-dialog :is(input, select, textarea, button, .rich-check),
        .messenger-dialog .ca-dialog-actions button { min-height: 48px; }
        .messenger-dialog .ca-dialog :is(.ca-btn-text, .ca-btn-filled) {
          border: 1px solid var(--divider-color); border-radius: var(--ca-r-md); padding: 0 12px; }
        .messenger-dialog .ca-dialog .ca-btn-filled { border-color: transparent; }
        .messenger-dialog button:disabled { opacity: .6; }
        .rich-attachment input[type="file"] { padding-block: 0; }
        .rich-attachment ::file-selector-button { min-height: 48px; font: inherit; }
        .rich-attachment .add-poll-option { justify-self: start; }
        .rich-attachment .rich-check { display: flex; align-items: center; gap: 10px; width: fit-content; cursor: pointer; }
        .rich-attachment .rich-check input { width: 20px; min-height: auto; accent-color: var(--primary-color); }
        .rich-attachment .rich-attachment-error { color: var(--error-color); overflow-wrap: anywhere; }
        .rich-attachment .rich-attachment-error:empty, .rich-attachment [hidden] { display: none; }
        .group-create-dialog .group-create-fields { display: grid; gap: 12px; }
        .group-create-dialog legend { padding: 0; margin-bottom: 4px; }
        .group-create-dialog .group-create-contacts { max-height: min(24dvh, 240px); overflow: auto;
          border: 1px solid var(--divider-color); border-radius: var(--ca-r-sm); }
        .group-create-dialog .group-create-contacts:empty, .group-create-dialog p:empty { display: none; }
        .group-create-dialog .group-create-contact { display: flex; align-items: center; gap: 10px;
          min-height: 48px; padding: 0 10px; overflow-wrap: anywhere; cursor: pointer; }
        .group-create-dialog .group-create-contact + .group-create-contact { border-top: 1px solid var(--divider-color); }
        .group-create-dialog .group-create-contact input { width: 20px; min-height: auto; margin: 0; flex: none;
          accent-color: var(--primary-color); }
        .group-create-dialog .group-create-contact input:focus { box-shadow: none; }
        .group-create-dialog .group-create-contact:has(input:focus-visible) {
          outline: 2px solid var(--primary-color); outline-offset: -2px; }
        .group-create-dialog .ca-dialog .ca-dialog-actions button { min-height: 48px; }
        .group-create-dialog .group-create-error { color: var(--error-color); }
        .status-dialog .status-hint { color: var(--ca-sub, var(--secondary-text-color)); font-size: var(--ca-fs-sm); }
        .status-dialog .status-form { display: grid; gap: 12px; margin-bottom: 16px; }
        .status-dialog :is(.status-form, button)[hidden], .status-dialog .status-error:empty { display: none; }
        .status-dialog .status-error { color: var(--error-color); overflow-wrap: anywhere; }
        .status-dialog > .ca-dialog > .ca-dialog-actions { position: sticky; bottom: 0; padding-block: 12px; background: var(--card-background-color); }
        .status-dialog .ca-dialog-backdrop .ca-dialog { width: min(360px, 100%); }
        .bar-text .once-note { white-space: normal; }
        .status-group h4 { display: flex; align-items: center; gap: 10px; margin: 12px 0 8px; font-size: var(--ca-fs-md); }
        .status-group .avatar { color: #fff; }
        .status-item .tr-slot { display: none; }
        .status-item { padding: 8px 12px; margin-bottom: 8px; border-radius: var(--ca-r-md); background: var(--secondary-background-color, rgba(127,127,127,.12)); }
        .status-item p { margin: 6px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
        .status-item :is(img, video) { max-width: 100%; max-height: 50dvh; border-radius: var(--ca-r-sm); }
        .status-meta { display: flex; align-items: center; justify-content: space-between; min-height: 32px; color: var(--ca-sub, var(--secondary-text-color)); font-size: var(--ca-fs-xs); }
        .call-bar { flex: none; }
        .call-bar[hidden] { display: none; }
        .call-row { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25)); background: var(--secondary-background-color, rgba(127,127,127,.12)); }
        .call-row .bar-text span { white-space: normal; }
        .call-reject { min-height: 48px; padding: 0 16px; border: 0; border-radius: 999px; background: var(--error-color); color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
        .call-reject:disabled { opacity: .6; }
        .once-btn { min-width: 48px; min-height: 48px; }
        .once-btn.on { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); }
        .to-latest { position: absolute; right: 14px; bottom: 76px; z-index: 2; padding: 8px 14px; border: none; border-radius: var(--ca-r-lg); cursor: pointer;
          background: var(--card-background-color, #2a2a2a); color: var(--primary-text-color); box-shadow: 0 2px 6px rgba(0,0,0,.3); font: inherit; font-size: var(--ca-fs-sm); }
        .to-latest.new::after { content: ' •'; color: var(--ca-primary-text, var(--primary-color)); font-weight: 700; }

        .gallery { position: absolute; inset: 0; z-index: 6; display: flex; flex-direction: column; background: var(--card-background-color, #1c1c1c); }
        .gallery[hidden], .g-viewer[hidden] { display: none !important; }
        .gallery:focus, .g-viewer:focus { outline: none; }
        .g-head { display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .g-title { flex: 1; min-width: 0; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-tabs { display: flex; flex-wrap: wrap; flex: none; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .g-tab { flex: 1 0 auto; min-width: 48px; min-height: 48px; padding: 0 6px; border: none; border-bottom: 3px solid transparent; background: none; color: var(--ca-sub, var(--secondary-text-color)); font: inherit; font-weight: 600; cursor: pointer; }
        .gallery .g-tab { font-size: var(--ca-fs-sm); }
        .g-tab[aria-selected="true"] { color: var(--ca-primary-text, var(--primary-color)); border-bottom-color: var(--primary-color); }
        .g-tab:focus-visible, .g-action:focus-visible, .global-hit:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
        .gallery .icon-btn, .g-nav { min-width: 48px; min-height: 48px; }
        .g-info { flex: 1; overflow: auto; padding: 12px; }
        .g-profile { display: flex; gap: 12px; align-items: center; overflow-wrap: anywhere; }
        .g-profile h3 { margin: 0 0 4px; font-size: var(--ca-fs-md); }
        .g-profile span, .g-pin, .g-member-name small { color: var(--ca-sub, var(--secondary-text-color)); }
        .g-profile .avatar { color: #fff; }
        .g-description { white-space: pre-wrap; overflow-wrap: anywhere; }
        .g-counts { display: flex; justify-content: space-around; text-align: center; padding: 8px 0; }
        .g-counts dd { margin: 4px 0 0; font-weight: 600; }
        .g-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
        .g-manage, .g-members li { border-top: 1px solid var(--divider-color); padding-top: 12px; }
        .g-action { min-height: 48px; min-width: 48px; max-width: 100%; padding: 6px 12px; border: 1px solid var(--divider-color);
          border-radius: var(--ca-r-md); background: var(--secondary-background-color, transparent); color: inherit; font: inherit; cursor: pointer; }
        .g-action[aria-disabled="true"] { opacity: .6; cursor: default; }
        :host .ca-dialog-backdrop .ca-dialog :is(input, select, textarea, .ca-dialog-actions button, .ca-choice-list button) { min-height: 48px; }
        .g-members { list-style: none; padding: 0; }
        .g-members li { padding-bottom: 12px; overflow-wrap: anywhere; }
        .g-body { flex: 1; overflow-y: auto; padding-bottom: 12px; }
        .g-month { padding: 12px 12px 6px; font-size: var(--ca-fs-xs); font-weight: 600; color: var(--ca-sub, var(--secondary-text-color)); text-transform: uppercase; letter-spacing: .04em; }
        .g-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 3px; padding: 0 3px; }
        .g-tile { position: relative; aspect-ratio: 1; border: none; padding: 0; overflow: hidden; cursor: pointer; background: rgba(127,127,127,.15); color: var(--ca-sub, var(--secondary-text-color)); }
        .g-tile img { width: 100%; height: 100%; object-fit: cover; display: block; }
        .g-tile .g-badge { position: absolute; left: 4px; bottom: 4px; display: flex; align-items: center; gap: 2px; padding: 1px 6px; border-radius: var(--ca-r-sm);
          background: rgba(0,0,0,.55); color: #fff; font-size: var(--ca-fs-xs); }
        .g-tile.video { display: flex; align-items: center; justify-content: center; --mdc-icon-size: 36px; }
        .g-tile .media { font-size: var(--ca-fs-xs); padding: 4px; }
        .g-row { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.12)); }
        .g-row .g-main { flex: 1; min-width: 0; min-height: 48px; display: flex; flex-direction: column; justify-content: center; gap: 2px; color: inherit; text-decoration: none; cursor: pointer; }
        .g-row .g-name { font-size: var(--ca-fs-sm); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-row .g-meta, .g-row .g-snip { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-row .g-url { font-size: var(--ca-fs-xs); color: var(--ca-primary-text, var(--primary-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-ico { flex: none; width: 44px; height: 44px; border-radius: var(--ca-r-sm); display: flex; align-items: center; justify-content: center; background: rgba(127,127,127,.15); color: var(--ca-primary-text, var(--primary-color)); }
        .g-more { display: block; margin: 12px auto; padding: 8px 16px; min-height: 48px; border: 1px solid var(--divider-color, rgba(127,127,127,.35)); border-radius: var(--ca-r-lg);
          background: none; color: var(--primary-text-color); font: inherit; font-size: var(--ca-fs-sm); cursor: pointer; }
        .g-viewer { position: absolute; inset: 0; z-index: 7; display: flex; flex-direction: column; background: #000; color: #fff; touch-action: pan-y; }
        .g-viewer .icon-btn { color: #fff; }
        .g-vbar { display: flex; align-items: center; gap: 6px; padding: 6px 8px; background: rgba(0,0,0,.6); }
        .g-vinfo { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: var(--ca-fs-xs); }
        .g-vinfo strong { font-size: var(--ca-fs-sm); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-stage { flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; }
        .g-stage img, .g-stage video { max-width: 100%; max-height: 100%; object-fit: contain; }
        .g-stage .g-cap { position: absolute; left: 0; right: 0; bottom: 0; padding: 10px 14px; background: linear-gradient(transparent, rgba(0,0,0,.75)); font-size: var(--ca-fs-sm); }
        .g-nav { position: absolute; top: 50%; transform: translateY(-50%); width: 44px; height: 44px; border: none; border-radius: 50%; cursor: pointer;
          background: rgba(0,0,0,.45); color: #fff; --mdc-icon-size: 28px; }
        .g-nav.prev { left: 8px; } .g-nav.next { right: 8px; }
        .g-nav[disabled] { display: none; }
        .composer[hidden] { display: none !important; }
        .archive-panel { position: absolute; inset: 0; z-index: 6; display: flex; flex-direction: column; background: var(--card-background-color, #1c1c1c); }
        .archive-panel[hidden] { display: none !important; }
        .arch-body { flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 12px; }
        .arch-stats { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); padding: 8px 10px; border-radius: var(--ca-r-sm); background: rgba(127,127,127,.12); }
        .arch-card { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border-radius: var(--ca-r-md); border: 1px solid var(--divider-color, rgba(127,127,127,.22)); }
        .arch-sec-title { font-size: var(--ca-fs-sm); font-weight: 600; }
        .arch-hint { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); line-height: 1.4; }
        .arch-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
        .arch-col { flex-direction: column; align-items: stretch; }
        .arch-q, .arch-import-name { flex: 1; min-width: 160px; min-height: 38px; padding: 6px 10px; border-radius: var(--ca-r-sm); border: 1px solid var(--divider-color, rgba(127,127,127,.35)); background: var(--card-background-color, #1c1c1c); color: var(--primary-text-color); font: inherit; font-size: var(--ca-fs-sm); }
        .arch-file { flex: 1; min-width: 0; font-size: var(--ca-fs-xs); color: var(--primary-text-color); }
        .arch-btn-pri { min-height: 38px; padding: 6px 14px; border: none; border-radius: var(--ca-r-sm); background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); font: inherit; font-size: var(--ca-fs-sm); font-weight: 600; cursor: pointer; }
        .arch-btn-pri:disabled { opacity: .6; cursor: default; }
        .arch-results, .arch-chats { display: flex; flex-direction: column; gap: 4px; }
        .arch-hit, .arch-chat { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px; border-radius: var(--ca-r-sm); cursor: pointer; border: 1px solid transparent; }
        .arch-hit:hover, .arch-chat:hover { background: rgba(127,127,127,.14); border-color: var(--divider-color, rgba(127,127,127,.25)); }
        .arch-meta { display: flex; justify-content: space-between; gap: 8px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .arch-meta strong { color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .arch-snip { font-size: var(--ca-fs-sm); color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      </style>
      <div class="wrap" data-mode="list">
        <div class="reader-bar" hidden role="status" aria-live="polite">
          <ha-icon icon="mdi:account-voice"></ha-icon>
          <span class="reader-label"></span>
          <button type="button" class="icon-btn" data-read="pause" aria-label="${caT('Pause')}"><ha-icon icon="mdi:pause"></ha-icon></button>
          <button type="button" class="icon-btn" data-read="next" title="${caT('Nächster Chat')}" aria-label="${caT('Nächster Chat')}"><ha-icon icon="mdi:skip-next"></ha-icon></button>
          <button type="button" class="icon-btn" data-read="stop" aria-label="${caT('Vorlesen beenden')}"><ha-icon icon="mdi:stop"></ha-icon></button>
        </div>
        <section class="list-pane">
          <div class="call-bar" hidden role="alert"></div>
          <div class="global-bar" role="search" aria-label="${caT('Alle Messenger durchsuchen')}">
            <input class="global-input" type="search" maxlength="100" enterkeyhint="search"
              placeholder="${caT('Alle Messenger durchsuchen')}" aria-label="${caT('Alle Messenger durchsuchen')}" aria-controls="globalSearchResults">
            <button type="button" class="icon-btn global-close" aria-label="${caT('Suche schließen')}" hidden><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
          <div class="global-search" hidden>
            <div class="g-tabs" role="tablist" aria-label="${caT('Suchkategorien')}">${caMsgTabsHtml(CA_GLOBAL_SEARCH_TABS, 'globalSearchResults')}</div>
            <div class="global-results" id="globalSearchResults" role="tabpanel" tabindex="0">
              <div class="hint global-status" role="status"></div>
              <div class="global-hits"></div>
              <button type="button" class="g-more global-more" hidden>${caT('Mehr laden')}</button>
            </div>
          </div>
          <div class="local-chats">
            <div class="list-head">
              <input class="search chat-filter-input" type="search" placeholder="${caT('Chats durchsuchen')}" aria-label="${caT('Chats durchsuchen')}">
              <button class="icon-btn new-chat" title="${caT('Neuer Chat')}" aria-label="${caT('Neuer Chat')}" hidden><ha-icon icon="mdi:message-plus-outline"></ha-icon></button>
              <button type="button" class="icon-btn new-group" title="${caT('Neue Gruppe')}" aria-label="${caT('Neue Gruppe')}" hidden><ha-icon icon="mdi:account-multiple-plus-outline" aria-hidden="true"></ha-icon></button>
              <button type="button" class="icon-btn new-bridge" title="${caT('Brücke anlegen')}" aria-label="${caT('Brücke anlegen')}" hidden><ha-icon icon="mdi:bridge" aria-hidden="true"></ha-icon></button>
              <button type="button" class="icon-btn status-btn" title="${caT('Status ansehen')}" aria-label="${caT('Status ansehen')}" hidden><ha-icon icon="mdi:circle-double" aria-hidden="true"></ha-icon></button>
              <button class="icon-btn read-unread" title="${caT('Ungelesene vorlesen')}" aria-label="${caT('Ungelesene vorlesen')}" hidden><ha-icon icon="mdi:account-voice"></ha-icon></button>
              <button class="icon-btn archive-btn" title="${caT('Nachrichtenarchiv &amp; WhatsApp-Import')}" aria-label="${caT('Nachrichtenarchiv')}"><ha-icon icon="mdi:database-search-outline"></ha-icon></button>
              <button class="icon-btn refresh" title="${caT('Neu laden')}" aria-label="${caT('Neu laden')}"><ha-icon icon="mdi:refresh"></ha-icon></button>
            </div>
            <div class="read-pop" hidden role="menu" aria-label="${caT('Vorlesen auf')}"></div>
            <div class="status"></div>
            <div class="chat-filters" role="tablist" aria-label="${caT('Chatfilter')}">
              ${[
                ['all', caT('Alle')],
                ['unread', caT('Ungelesen')],
                ['group', caT('Gruppen')],
                ['channel', caT('Kanäle')],
                ['pinned', caT('Angeheftet')],
                ['starred', caT('Markiert')],
              ].map(([id, label]) => `<button type="button" role="tab" aria-selected="${this._chatFilter === id}" class="chat-filter ${this._chatFilter === id ? 'on' : ''}" data-cfilter="${id}">${label}</button>`).join('')}
            </div>
            <div class="starred-copy" hidden role="dialog" aria-label="${caT('Gespeicherte Nachricht')}"></div>
            <div class="chat-list"></div>
          </div>
        </section>
        <section class="chat-pane">
          <div class="chat-head"></div>
          <div class="search-bar" hidden>
            <input class="msg-search" type="search" placeholder="${caT('Im Chat suchen – Enter')}" aria-label="${caT('Im Chat suchen')}" enterkeyhint="search">
            <button type="button" class="icon-btn search-close" aria-label="${caT('Suche schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
          <div class="selection-bar" hidden>
            <span role="status"></span>
            ${[['forward', 'mdi:share-outline', caT('Weiterleiten')], ['delete', 'mdi:delete-outline', caT('Für alle löschen')],
              ['cancel', 'mdi:close', caT('Abbrechen')]].map(([action, icon, label]) =>
              `<button type="button" class="icon-btn" data-batch="${action}" title="${caEscape(label)}" aria-label="${caEscape(label)}"><ha-icon icon="${icon}"></ha-icon></button>`).join('')}
          </div>
          <div class="msgs"></div>
          <div class="msg-menu" hidden></div>
          <div class="results" hidden></div>
          <button type="button" class="to-latest" hidden><ha-icon icon="mdi:arrow-down"></ha-icon> ${caT('Neueste')}</button>
          <div class="reply-bar" hidden></div>
          <div class="attach-bar" hidden></div>
          <div class="sched-bar" hidden></div>
          <div class="sched-pop" hidden role="dialog" aria-label="${caT('Später senden')}"></div>
          <div class="mention-pop" hidden role="listbox" aria-label="${caT('Person erwähnen')}"></div>
          <div class="attach-pop" id="attachment-menu" hidden role="menu" aria-label="${caT('Anhang oder Standort senden')}"></div>
          <dialog class="messenger-dialog rich-attachment"></dialog>
          <div class="emoji-pop" hidden role="dialog" aria-label="${caT('Emoji auswählen')}"></div>
          <div class="rec-bar" hidden>
            <button type="button" class="icon-btn" data-act="rec-cancel" aria-label="${caT('Aufnahme verwerfen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
            <span class="rec-dot"></span>
            <div class="rec-time">0:00</div>
            <button type="button" class="rec-send" data-act="rec-send" aria-label="${caT('Sprachnachricht senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
          </div>
          <form class="composer">
            <button type="button" class="icon-btn attach" title="${caT('Anhang senden')}" aria-label="${caT('Anhang senden')}" aria-controls="attachment-menu"><ha-icon icon="mdi:paperclip"></ha-icon></button>
            <button type="button" class="icon-btn emoji-btn" title="${caT('Emoji einfügen')}" aria-label="${caT('Emoji einfügen')}"><ha-icon icon="mdi:emoticon-outline"></ha-icon></button>
            <input type="file" class="file-input" hidden>
            <textarea rows="1" placeholder="${caT('Nachricht')}" aria-label="${caT('Nachricht')}"></textarea>
            <button type="button" class="icon-btn translate-out" hidden><ha-icon icon="mdi:translate"></ha-icon></button>
            <button type="button" class="icon-btn schedule" title="${caT('Später senden')}" aria-label="${caT('Später senden')}" hidden><ha-icon icon="mdi:clock-outline"></ha-icon></button>
            <button class="send" type="button" aria-label="${caT('Senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
          </form>
          <div class="draft-link-preview" hidden>
            <div class="draft-link-content" aria-live="polite"></div>
            <button type="button" class="icon-btn dismiss-link-preview" aria-label="${caEscape(caT('Linkvorschau ausblenden'))}"><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
        </section>
        <div class="gallery" hidden role="dialog" aria-modal="true" aria-label="${caT('Chat-Info')}">
          <div class="g-head">
            <button type="button" class="icon-btn" data-g="close" aria-label="${caT('Zurück zum Chat')}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
            <div class="g-title"></div>
          </div>
          <div class="g-tabs" role="tablist" aria-label="${caT('Chat-Info')}">${caMsgTabsHtml([
            { kind: 'info', label: caT('Info') }, ...CA_GALLERY_TABS, { kind: 'members', label: caT('Mitglieder') },
          ], 'chatInfoPanel')}</div>
          <div class="g-content" id="chatInfoPanel" role="tabpanel" tabindex="0">
            <div class="g-info"></div>
            <div class="g-body" hidden></div>
          </div>
          <div class="g-viewer" hidden tabindex="-1">
            <div class="g-vbar">
              <button type="button" class="icon-btn" data-g="vclose" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              <div class="g-vinfo"></div>
              <button type="button" class="icon-btn" data-g="vjump" title="${caT('Im Chat zeigen')}" aria-label="${caT('Im Chat zeigen')}"><ha-icon icon="mdi:message-arrow-left-outline"></ha-icon></button>
              <button type="button" class="icon-btn" data-g="vsave" title="${caT('Herunterladen')}" aria-label="${caT('Herunterladen')}"><ha-icon icon="mdi:download"></ha-icon></button>
            </div>
            <div class="g-stage"></div>
            <button type="button" class="g-nav prev" data-g="prev" aria-label="${caT('Vorheriges')}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
            <button type="button" class="g-nav next" data-g="next" aria-label="${caT('Nächstes')}"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
          </div>
        </div>
        <div class="archive-panel" hidden role="dialog" aria-label="${caT('Nachrichtenarchiv')}">
          <div class="g-head">
            <button type="button" class="icon-btn" data-arch="close" aria-label="${caT('Zurück')}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
            <div class="g-title">${caT('Nachrichtenarchiv (SQLite)')}</div>
            <button type="button" class="icon-btn" data-arch="refresh" title="${caT('Aktualisieren')}" aria-label="${caT('Aktualisieren')}"><ha-icon icon="mdi:refresh"></ha-icon></button>
          </div>
          <div class="arch-body">
            <div class="arch-stats">${caT('Lade Archiv-Status …')}</div>
            <div class="arch-card">
              <div class="arch-sec-title">${caT('Archiv durchsuchen')}</div>
              <div class="arch-row">
                <input type="search" class="arch-q" placeholder="${caT('Im gesamten Archiv suchen (mind. 2 Zeichen)')}" aria-label="${caT('Im Archiv suchen')}">
                <button type="button" class="arch-btn-pri" data-arch="search">${caT('Suchen')}</button>
              </div>
              <div class="arch-results"></div>
            </div>
            <div class="arch-card">
              <div class="arch-sec-title">${caT('WhatsApp-Export importieren (.txt / .zip)')}</div>
              <div class="arch-hint">${caT('Importiert einen aus WhatsApp exportierten Chat („Chat exportieren → Ohne Medien“) dauerhaft in das lokale SQLite-Archiv.')}</div>
              <div class="arch-row arch-col">
                <input type="text" class="arch-import-name" placeholder="${caT('Chat-Name (optional, sonst Dateiname)')}" aria-label="${caT('Chat-Name für Import')}">
                <div class="arch-row">
                  <input type="file" class="arch-file" accept=".txt,.zip,text/plain,application/zip" aria-label="${caT('WhatsApp-Exportdatei wählen')}">
                  <button type="button" class="arch-btn-pri" data-arch="import">${caT('Importieren')}</button>
                </div>
              </div>
            </div>
            <div class="arch-card">
              <div class="arch-sec-title">${caEscape(caT('Archivierte & importierte Chats'))}</div>
              <div class="arch-chats"><div class="hint">${caT('Lade …')}</div></div>
            </div>
          </div>
        </div>
      </div>
      <dialog class="messenger-dialog group-create-dialog" aria-labelledby="group-create-title"></dialog>
      <dialog class="messenger-dialog status-dialog" aria-labelledby="status-title"></dialog>
    `;
    const root = this.shadowRoot;
    root.querySelector('.chat-filter-input').addEventListener('input', (ev) => {
      this._filter = ev.target.value.toLowerCase();
      this._renderList();
    });
    root.querySelector('.chat-filters')?.addEventListener('click', (ev) => {
      const btn = ev.target.closest('.chat-filter');
      if (btn) this._setChatFilter(btn.dataset.cfilter);
    });
    root.querySelector('.archive-btn').addEventListener('click', () => this._openArchive());
    root.querySelector('.archive-panel').addEventListener('click', (ev) => {
      const act = ev.target.closest('[data-arch]');
      if (act) {
        if (act.dataset.arch === 'close') this._closeArchive();
        else if (act.dataset.arch === 'refresh') this._refreshArchive();
        else if (act.dataset.arch === 'search') this._runArchiveSearch();
        else if (act.dataset.arch === 'import') this._importWhatsappArchive();
        return;
      }
      const chatRow = ev.target.closest('.arch-chat, .arch-hit');
      if (chatRow) {
        const { module, id, name, messageId, anchor } = chatRow.dataset;
        this._openArchivedChat(module, id, name, messageId ? { id: messageId, anchor, archived: true } : null);
      }
    });
    root.querySelector('.arch-q').addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); this._runArchiveSearch(); }
    });
    root.querySelector('.refresh').addEventListener('click', () => this._reload());
    root.querySelector('.new-chat').addEventListener('click', () => this._newChat());
    root.querySelector('.new-group').addEventListener('click', () => this._newGroup());
    root.querySelector('.status-btn').addEventListener('click', () => this._openStatus());
    root.querySelector('.call-bar').addEventListener('click', (ev) => {
      const reject = ev.target.closest('.call-reject');
      if (reject) this._rejectCall(reject);
    });
    root.querySelector('.new-bridge').addEventListener('click', () => this.onNewBridge?.());
    root.querySelector('.read-unread').addEventListener('click', () => {
      if (this._readTargets().length) this._toggleReadPop();
      else this._readUnread(this._unreadToRead());
    });
    root.querySelector('.read-pop').addEventListener('click', (ev) => {
      const opt = ev.target.closest('.read-opt');
      if (!opt) return;
      this._setReadTarget(opt.dataset.target);
      this._toggleReadPop(false);
      this._readUnread(this._unreadToRead());
    });
    root.querySelector('.reader-bar').addEventListener('click', (ev) => {
      const btn = ev.target.closest('[data-read]');
      if (!btn) return;
      if (btn.dataset.read === 'pause') this._reader.togglePause();
      else if (btn.dataset.read === 'next') this._reader.skipGroup();
      else this._reader.stop();
    });
    root.querySelector('.chat-list').addEventListener('click', (ev) => {
      const readBtn = ev.target.closest('.read-chat');
      if (readBtn) {
        ev.stopPropagation();
        const r = readBtn.closest('.chat');
        const chat = this._findChat(r.dataset.module, r.dataset.id);
        if (chat) this._readUnread([chat]);
        return;
      }
      const unstarBtn = ev.target.closest('.unstar-btn');
      if (unstarBtn) {
        ev.stopPropagation();
        const idx = Number(unstarBtn.closest('.starred-item')?.dataset.sidx);
        const item = this._starredList.items[idx];
        if (item) this._unstarFromList(item);
        return;
      }
      if (ev.target.closest('.starred-more')) {
        this._loadStarredList(false);
        return;
      }
      const starredRow = ev.target.closest('.starred-item');
      if (starredRow) {
        const item = this._starredList.items[Number(starredRow.dataset.sidx)];
        if (item) this._openStarredItem(item);
        return;
      }
      const row = ev.target.closest('.chat');
      if (row) this._openChat(row.dataset.module, row.dataset.id);
    });
    root.querySelector('.starred-copy')?.addEventListener('click', (ev) => {
      if (ev.target.closest('.starred-copy-close')) {
        ev.currentTarget.hidden = true;
      }
    });
    root.querySelector('.chat-head').addEventListener('click', (ev) => {
      if (ev.target.closest('.back')) this._closeChat();
      else if (ev.target.closest('.search-toggle')) this._openSearch();
      else if (ev.target.closest('.info-toggle')) this._openChatInfo();
    });
    const searchInput = root.querySelector('.msg-search');
    searchInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); this._runSearch(searchInput.value); }
      else if (ev.key === 'Escape') this._closeSearch();
    });
    root.querySelector('.search-close').addEventListener('click', () => this._closeSearch());
    root.querySelector('.results').addEventListener('click', (ev) => {
      const hit = ev.target.closest('.hit');
      if (hit && this._search && this._search.results) this._jumpTo(this._search.results[Number(hit.dataset.idx)]);
    });
    root.querySelector('.to-latest').addEventListener('click', () => this._loadMessages(true));
    this._wireGallery();
    this._wireGlobalSearch();
    root.querySelector('.chat-pane').addEventListener('click', (ev) => {
      const act = ev.target.closest('[data-act]');
      if (!act) return;
      const name = act.dataset.act;
      if (name === 'cancel-reply') this._setReply(null);
      else if (name === 'cancel-attach') this._setAttach(null);
      else if (name === 'toggle-once') {
        this._attachOnce = !this._attachOnce;
        this._setAttach(this._attach);
        root.querySelector('.once-btn')?.focus();
      }
      else if (name === 'rec-cancel') this._stopRec(true);
      else if (name === 'rec-send') this._stopRec(false);
      else if (name.startsWith('sched-')) this._schedAction(name, act);
    });
    const form = root.querySelector('.composer');
    const input = root.querySelector('textarea');
    const fileInput = root.querySelector('.file-input');
    root.querySelector('.dismiss-link-preview').addEventListener('click', () => {
      if (!this._open) return;
      this._draftLinkDismissed.add(this._chatKey(this._open.module, this._open.id));
      this._clearDraftLink();
      input.focus();
    });
    form.addEventListener('submit', (ev) => { ev.preventDefault(); this._send(); });
    root.querySelector('.send').addEventListener('click', () => {
      if (root.querySelector('.send').dataset.mode === 'mic') this._startRec();
      else this._send();
    });
    root.querySelector('.translate-out')?.addEventListener('click', () => this._translateDraft());
    root.querySelector('.emoji-btn')?.addEventListener('click', () => {
      if (this._emojiPop) this._closeEmojiPop();
      else this._openEmojiPop();
    });
    root.querySelector('.emoji-pop')?.addEventListener('click', (ev) => {
      const cat = ev.target.closest('.emoji-cat');
      if (cat) { this._emojiCat = cat.dataset.cat; this._renderEmojiPop(); return; }
      const item = ev.target.closest('.emoji-item');
      if (item) this._insertEmoji(item.dataset.emoji);
      if (ev.target.closest('.emoji-close')) this._closeEmojiPop();
    });
    root.querySelector('.emoji-pop')?.addEventListener('input', (ev) => {
      if (ev.target.classList.contains('emoji-search')) this._renderEmojiGrid(ev.target.value);
    });
    const attach = root.querySelector('.attach');
    attach.addEventListener('click', () => {
      if (this._hasAttachmentMenu()) {
        if (this._attachPop) this._closeAttachPop();
        else this._openAttachPop();
      } else {
        fileInput.click();
      }
    });
    attach.addEventListener('keydown', (ev) => {
      if ((ev.key === 'ArrowDown' || ev.key === 'ArrowUp') && this._hasAttachmentMenu()) {
        ev.preventDefault();
        this._openAttachPop(ev.key === 'ArrowUp');
      }
    });
    root.querySelector('.mention-pop')?.addEventListener('click', (ev) => {
      const opt = ev.target.closest('.mention-opt');
      if (opt) this._pickMention(Number(opt.dataset.idx));
    });
    root.querySelector('.attach-pop')?.addEventListener('click', (ev) => {
      const opt = ev.target.closest('.attach-opt');
      if (!opt) return;
      const act = opt.dataset.loc;
      this._closeAttachPop(true);
      if (act === 'file') fileInput.click();
      else if (act === 'gps') this._sendBrowserLocation();
      else if (act === 'zone') this._sendZoneLocation(opt.dataset.entity);
      else this._openRichAttachment(act);
    });
    root.querySelector('.attach-pop')?.addEventListener('keydown', (ev) => {
      const buttons = [...ev.currentTarget.querySelectorAll('button')];
      const index = buttons.indexOf(ev.target);
      const target = {
        ArrowDown: (index + 1) % buttons.length, ArrowUp: (index + buttons.length - 1) % buttons.length,
        Home: 0, End: buttons.length - 1,
      }[ev.key];
      if (ev.key === 'Escape' || ev.key === 'Tab') {
        this._closeAttachPop(true);
        if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); }
      } else if (target !== undefined) {
        ev.preventDefault();
        buttons[target]?.focus();
      }
    });
    root.querySelector('.schedule').addEventListener('click', () => (this._schedPop ? this._closeSchedPop() : this._openSchedPop()));
    fileInput.addEventListener('change', () => {
      const file = fileInput.files && fileInput.files[0];
      fileInput.value = '';
      if (file) this._setAttach(file);
    });
    input.addEventListener('paste', (ev) => {
      if (!this._supports('media_send')) return;
      const file = Array.from((ev.clipboardData && ev.clipboardData.files) || []).find((f) => f.type.startsWith('image/'));
      if (file) { ev.preventDefault(); this._setAttach(file); }
    });
    input.addEventListener('input', () => {
      if (this._open && !input.value.trim()) {
        this._draftLinkDismissed.delete(this._chatKey(this._open.module, this._open.id));
      }
      this._saveDraft(this._open, input.value);
      this._autoGrow(input);
      this._renderComposer();
      this._sendTyping(input);
      this._updateMentionPop(input);
    });
    input.addEventListener('keydown', (ev) => {
      if (this._mentionList.length) {
        if (ev.key === 'ArrowDown') { ev.preventDefault(); this._moveMention(1); return; }
        if (ev.key === 'ArrowUp') { ev.preventDefault(); this._moveMention(-1); return; }
        if (ev.key === 'Enter' || ev.key === 'Tab') { ev.preventDefault(); this._pickMention(this._mentionIdx); return; }
        if (ev.key === 'Escape') { ev.preventDefault(); this._closeMentionPop(); return; }
      }
      if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && window.matchMedia('(pointer: fine)').matches) {
        ev.preventDefault();
        this._send();
      }
    });
    const msgs = root.querySelector('.msgs');
    msgs.addEventListener('scroll', () => {
      if (this._restoring || !msgs.isConnected) return;
      this._stick = msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 80;
      this._savedTop = msgs.scrollTop;
      if (msgs.scrollTop < 60 && msgs.scrollHeight > msgs.clientHeight + 60) this._loadOlder();
    });
    root.querySelector('.selection-bar').addEventListener('click', (ev) => {
      const button = ev.target.closest('[data-batch]');
      if (button) this._batchAction(button.dataset.batch);
    });
    root.querySelector('.chat-pane').addEventListener('keydown', (ev) => {
      if (this._selection && ev.key === 'Escape' && !this._selection.busy) {
        ev.stopPropagation();
        this._batchAction('cancel');
      }
    });
    msgs.addEventListener('click', (ev) => {
      if (this._selection) {
        ev.preventDefault();
        const row = ev.target.closest('.msg[data-id]');
        if (row) this._toggleSelection(this._msgById(row.dataset.id));
        return;
      }
      const call = ev.target.closest('.contact-call');
      if (call) {
        if (this.canDialContact?.()) this.onDialContact?.(call.dataset.number);
        return;
      }
      const vote = ev.target.closest('button.poll-option, .poll-submit');
      if (vote) {
        this._pollClick(this._msgById(vote.closest('.msg').dataset.id), vote);
        return;
      }
      const reaction = ev.target.closest('.msg-reaction');
      if (reaction) {
        if (reaction.matches('button')) {
          this._setReaction(this._msgById(reaction.closest('.msg').dataset.id), reaction.dataset.reaction);
        } else {
          reaction.focus({ preventScroll: true });
        }
        return;
      }
      const actions = ev.target.closest('.msg-actions');
      if (actions) { this._openMsgMenu(actions.closest('.msg'), actions); return; }
      const img = ev.target.closest('img.photo') || ev.target.closest('.album-photo')?.querySelector('img');
      if (img && img.src) { window.open(img.src, '_blank', 'noopener'); return; }
      const quote = ev.target.closest('.quote');
      if (quote) { this._scrollToMessage(quote.dataset.reply); return; }
      const play = ev.target.closest('button.play');
      if (play) { this._play(play); return; }
      const file = ev.target.closest('a.file');
      if (file) { ev.preventDefault(); this._download(file); }
    });
    // Long press opens the same menu as the button and right-click.
    // Opens on release; the menu taps are real gestures, so iOS plays audio.
    const press = { timer: 0, el: null, x: 0, y: 0, armed: false, swallow: false };
    root.addEventListener('pointerdown', () => { press.swallow = false; }, true);
    const pressEnd = () => {
      clearTimeout(press.timer);
      if (press.el) press.el.classList.remove('pressing');
      press.el = null;
      press.armed = false;
    };
    msgs.addEventListener('pointerdown', (ev) => {
      pressEnd();
      if (this._selection) return;
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      const el = ev.target.closest('.msg[data-id]');
      if (!el || ev.target.closest('a, button, audio, video, img.photo, .msg-reaction')) return;
      press.el = el; press.x = ev.clientX; press.y = ev.clientY;
      press.timer = setTimeout(() => {
        press.armed = true;
        el.classList.add('pressing');
        if (navigator.vibrate) navigator.vibrate(15);
      }, CA_READ_PRESS_MS);
    });
    msgs.addEventListener('pointermove', (ev) => {
      if (press.el && Math.hypot(ev.clientX - press.x, ev.clientY - press.y) > 10) pressEnd();
    });
    msgs.addEventListener('pointerup', () => {
      if (press.armed && press.el) {
        press.swallow = true;
        setTimeout(() => { press.swallow = false; }, 400);
        this._openMsgMenu(press.el);
      }
      pressEnd();
    });
    msgs.addEventListener('pointercancel', pressEnd);
    msgs.addEventListener('scroll', () => { pressEnd(); this._closeMsgMenu(); }, { passive: true });
    root.querySelector('.msg-menu').addEventListener('click', (ev) => {
      const reaction = ev.target.closest('button[data-choose-reaction]');
      if (reaction) {
        const message = this._menuMsg;
        this._closeMsgMenu(true);
        this._setReaction(message, reaction.dataset.chooseReaction);
        return;
      }
      const btn = ev.target.closest('button[data-act]');
      if (btn) this._msgMenuAction(btn.dataset.act);
      else if (ev.target.classList.contains('msg-menu')) this._closeMsgMenu();
    });
    msgs.addEventListener('contextmenu', (ev) => {
      if (this._selection) { ev.preventDefault(); return; }
      if (press.el || press.swallow) ev.preventDefault();
      const el = ev.target.closest('.msg[data-id]');
      if (ev.button !== 2 || !el || ev.target.closest('a, button, audio, video, img.photo, .msg-reaction')) return;
      ev.preventDefault();
      this._openMsgMenu(el);
    });
    msgs.addEventListener('keydown', (ev) => {
      const el = ev.target;
      if (this._selection) {
        if (el.matches('.msg[aria-checked]') && ['Enter', ' '].includes(ev.key)) {
          ev.preventDefault();
          this._toggleSelection(this._msgById(el.dataset.id));
        }
        return;
      }
      if (!el.matches('.msg[aria-haspopup]')) return;
      if (ev.key !== 'Enter' && ev.key !== 'ContextMenu' && !(ev.shiftKey && ev.key === 'F10')) return;
      ev.preventDefault();
      this._openMsgMenu(el);
    });
    root.querySelector('.msg-menu').addEventListener('keydown', (ev) => this._onMsgMenuKey(ev));
    for (const event of ['pointerover', 'focusin']) {
      msgs.addEventListener(event, (ev) => {
        const chip = ev.target.closest('.msg-reaction');
        if (chip) this._reactionSenders(chip);
      });
    }
    // A touch-generated click can land on the newly opened menu backdrop.
    root.addEventListener('click', (ev) => {
      if (press.swallow) { ev.stopPropagation(); ev.preventDefault(); press.swallow = false; }
    }, true);
    msgs.addEventListener('dblclick', (ev) => {
      if (this._selection) return;
      const el = ev.target.closest('.msg[data-id]');
      if (el && !ev.target.closest('a, button, audio, video, .msg-reaction') && this._open && this._open.kind !== 'channel') {
        this._setReply(this._msgById(el.dataset.id));
      }
    });
    this._resizeObserver = new ResizeObserver((entries) => {
      const width = entries[0].contentRect.width;
      this.toggleAttribute('wide', width >= 720);
    });
    this._resizeObserver.observe(this);
    this._renderHeader();
    this._renderMessages(true);
    this._renderComposer();
  }

