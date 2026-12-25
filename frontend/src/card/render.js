  _render() {
    if (this._isEngine() || !this.shadowRoot) return;

    if (!this._rendered) {
      this._disposeCameraView();
      this.shadowRoot.innerHTML = `
        <style>
          :host {
            display: block;
            --ca-bg: var(--ha-card-background, var(--card-background-color, #18191a));
            --ca-primary: var(--primary-color, #3b82f6);
            --ca-text: var(--primary-text-color, #ffffff);
            --ca-subtext: color-mix(in srgb, var(--secondary-text-color, #9ca3af) 80%, var(--primary-text-color, #ffffff));
            /* Accent and status colours as text or filled buttons, readable on light
               and dark themes (WCAG AA, D10) */
            --ca-primary-text: color-mix(in srgb, var(--primary-color, #3b82f6) 60%, var(--primary-text-color, #888));
            --ca-primary-fill: color-mix(in srgb, var(--primary-color, #3b82f6) 70%, #000);
            --ca-green-text: color-mix(in srgb, var(--ca-green) 55%, var(--ca-text));
            --ca-blue-text: color-mix(in srgb, var(--ca-blue) 55%, var(--ca-text));
            --ca-green: var(--green-color, #10b981);
            --ca-red: var(--red-color, #ef4444);
            --ca-blue: var(--blue-color, #60a5fa);
            --ca-purple: var(--purple-color, #a855f7);
            --ca-amber: var(--amber-color, #d97706);
            --ca-orange: var(--orange-color, #fb923c);
            --ca-sky: var(--light-blue-color, #38bdf8);
            --ca-muted: var(--disabled-text-color, #6b7280);
            --ca-radius: 20px;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
          }

          .card-box {
            background: var(--ca-bg);
            border-radius: var(--ca-radius);
            padding: 18px;
            color: var(--ca-text);
            box-shadow: 0 4px 24px rgba(0, 0, 0, 0.28);
            position: relative;
            overflow: hidden;
            min-height: 290px;
          }

          .card-box.is-tile {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            min-height: 0 !important;
          }
          .card-box.is-tile .header {
            display: none !important;
          }

          .card-box.is-panel {
            min-height: 520px;
            padding: 24px;
          }

          /* WashData & Bubble Card Pro Tile Layout */
          .ca-tile {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px 14px;
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-lg);
            gap: 12px;
            cursor: pointer;
            transition: background 0.18s ease, border-color 0.18s ease, transform 0.12s ease;
          }
          .ca-tile:hover {
            background: var(--ca-surface-2);
            border-color: var(--ca-border);
          }
          .ca-tile-icon {
            width: 44px;
            height: 44px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-lg);
            background: var(--ca-surface-2);
            flex-shrink: 0;
            position: relative;
          }
          .ca-tile-icon.online {
            background: rgba(59, 130, 246, 0.2);
            color: var(--ca-blue);
            border: 1.5px solid rgba(59, 130, 246, 0.35);
          }
          .ca-tile-icon.dnd {
            background: rgba(192, 132, 252, 0.2);
            color: var(--ca-purple);
            border: 1.5px solid rgba(192, 132, 252, 0.35);
          }
          .ca-status-dot {
            position: absolute;
            bottom: 2px;
            right: 2px;
            width: 10px;
            height: 10px;
            background: var(--ca-green);
            border-radius: 50%;
            border: 2px solid var(--ca-bg);
          }
          .ca-tile-info {
            display: flex;
            flex-direction: column;
            gap: 2px;
            min-width: 0;
            flex: 1;
          }
          .ca-tile-title {
            font-weight: 700;
            font-size: 0.92rem;
            color: var(--ca-text);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .ca-tile-subtitle {
            font-size: var(--ca-fs-xs);
            color: var(--ca-subtext);
            display: flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .ca-tile-pill {
            background: var(--ca-surface-2);
            padding: 1px 6px;
            border-radius: var(--ca-r-sm);
            font-size: 0.68rem;
            font-weight: 600;
          }
          .ca-tile-actions {
            display: flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
          }
          .ca-tile-btn {
            background: var(--ca-surface-2);
            border: 1px solid var(--ca-border);
            color: var(--ca-text);
            width: 38px;
            height: 38px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-md);
            padding: 0;
            cursor: pointer;
            transition: background 0.15s ease, transform 0.12s ease;
          }
          .ca-tile-btn:hover {
            background: var(--ca-surface-3);
            transform: scale(1.06);
          }
          .ca-tile-btn.primary {
            background: var(--ca-primary, #3b82f6);
            border-color: transparent;
            color: var(--ca-on-accent);
          }
          .ca-tile-btn.primary:hover {
            background: var(--ca-primary-fill, var(--ca-primary));
            filter: brightness(0.88);
          }
          .ca-tile-btn.active {
            background: rgba(192, 132, 252, 0.3);
            border-color: rgba(192, 132, 252, 0.5);
            color: var(--ca-purple);
          }

          .header {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 8px 12px;
            margin-bottom: 16px;
          }

          .header-actions {
            display: flex;
            flex-wrap: wrap;
            justify-content: flex-end;
            gap: 8px;
            align-items: center;
            margin-left: auto;
          }

          .header-actions .chip-btn,
          .station-badge {
            white-space: nowrap;
          }

          .dnd-label { margin-left: 6px; }

          /* Narrow cards (phones, small columns): bell icon only (v2.11.28) */
          .card-box { container-type: inline-size; }
          @container (max-width: 400px) {
            .dnd-label { display: none; }
          }

          .ca-title-stack { display: flex; align-items: center; gap: 8px; min-width: 0; }
          .ca-version { flex: none; font-size: 0.72rem; font-weight: 500; line-height: 1.2; padding: 2px 8px; border-radius: 10px;
            background: var(--ca-surface-1, rgba(127,127,127,.12)); color: var(--ca-subtext, var(--secondary-text-color)); white-space: nowrap; }
          .logo-wrap {
            min-width: 0;
            display: flex;
            align-items: center;
            gap: 10px;
            font-weight: 700;
            font-size: var(--ca-fs-lg);
            letter-spacing: -0.01em;
          }

          .ca-xplora-dot {
            align-self: center;
            flex: 0 0 9px;
            height: 9px;
            width: 9px;
            border-radius: 50%;
            background: var(--ca-primary-text);
          }
          .ca-tile-icon .ca-xplora-dot { position: absolute; top: 0; right: 0; }
          .ca-xplora-dot[hidden], .ca-xplora-banner[hidden] { display: none; }
          .ca-xplora-banner {
            display: flex;
            width: 100%;
            box-sizing: border-box;
            margin-bottom: 12px;
            border: 1px solid var(--ca-primary-text);
            border-radius: var(--ca-r-md);
            background: color-mix(in srgb, var(--ca-primary) 14%, var(--ca-bg));
            color: var(--ca-text);
          }
          .ca-xplora-banner button {
            min-width: 44px;
            min-height: 44px;
            padding: 8px;
            border: 0;
            border-radius: var(--ca-r-md);
            background: none;
            color: inherit;
            display: flex;
            align-items: center;
            justify-content: center;
          }
          .ca-xplora-banner button:focus-visible { outline: 2px solid var(--ca-primary-text); outline-offset: -2px; }
          .ca-xplora-banner .ca-xplora-open {
            flex: 1;
            justify-content: flex-start;
            gap: 8px;
            text-align: start;
          }
          .ca-xplora-open span { min-width: 0; overflow-wrap: anywhere; }

          .header-icon {
            width: 28px;
            height: 28px;
            border-radius: var(--ca-r-sm);
            object-fit: contain;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
          }

          .station-badge {
            background: var(--ca-surface-2);
            color: var(--ca-subtext);
            border: 1px solid var(--ca-border);
            font-family: inherit;
            cursor: pointer;
          }
          .header-actions .header-icon-btn,
          .header-actions .station-badge {
            box-sizing: border-box;
            width: 40px;
            height: 40px;
            min-width: 40px;
            min-height: 40px;
            padding: 0;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
          }
          .header-actions .header-icon-btn[hidden] { display: none; }
          .header-actions .header-icon-btn ha-icon,
          .header-actions .station-badge ha-icon { --mdc-icon-size: 20px; }
          .station-rename { display: inline-flex; align-items: center; gap: 6px; }
          .station-name-input {
            width: 9em;
            font: inherit;
            color: var(--primary-text-color);
            background: var(--card-background-color);
            border: 1px solid var(--primary-color);
            border-radius: 8px;
            padding: 4px 8px;
            height: 36px;
            box-sizing: border-box;
          }
          .station-name-save {
            border: none;
            background: var(--ca-primary-fill, var(--primary-color));
            color: var(--text-primary-color, #fff);
            border-radius: 50%;
            /* The generic button rule adds padding and min-height 40px,
               which made it an oval (v2.61.3) */
            box-sizing: border-box;
            flex: none;
            padding: 0;
            width: 36px;
            height: 36px;
            min-width: 36px;
            min-height: 36px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
          }

          .station-list {
            display: flex;
            flex-direction: column;
            gap: 10px;
          }






          .indicator {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: var(--ca-green);
          }

          .indicator.busy { background: var(--ca-amber); }
          .indicator.dnd { background: var(--ca-purple); }
          .indicator.offline { background: var(--ca-muted); }

          .remote-pill {
            font-size: 0.65rem;
            background: rgba(59, 130, 246, 0.2);
            color: var(--ca-blue);
            border: 1px solid rgba(59, 130, 246, 0.4);
            padding: 2px 6px;
            border-radius: var(--ca-r-sm);
            font-weight: 600;
          }

          .remote-pill.cloudflare {
            background: rgba(249, 115, 22, 0.2);
            color: var(--ca-orange);
            border-color: rgba(249, 115, 22, 0.4);
          }

          .remote-pill.tailscale {
            background: rgba(16, 185, 129, 0.2);
            color: var(--ca-green);
            border-color: rgba(16, 185, 129, 0.4);
          }

          .remote-pill.custom {
            background: rgba(168, 85, 247, 0.2);
            color: var(--ca-purple);
            border-color: rgba(168, 85, 247, 0.4);
          }



          .loopback-status { font-size: 0.8rem; margin-top: 8px; color: var(--ca-primary-text, var(--ca-primary)); }
          .loopback-status:empty { display: none; }
          .modal-close {
            background: none;
            border: none;
            color: var(--ca-subtext);
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            justify-content: center;
          }
          .modal-close:hover { background: var(--ca-surface-2); color: var(--ca-text); }
          .chip-btn {
            background: var(--ca-surface-2);
            border: 1px solid var(--ca-border);
            color: var(--ca-text);
            font-size: var(--ca-fs-xs);
            padding: 5px 10px;
            border-radius: var(--ca-r-md);
            cursor: pointer;
            transition: background 0.15s ease;
          }
          .chip-btn:hover {
            background: var(--ca-surface-3);
          }

          .door-btn {
            background: var(--ca-green) !important;
          }

          .modal-backdrop {
            /* Fixed to the viewport: the card can be shorter than the screen
               (panel on phones), an absolute overlay was cut off with it. */
            position: fixed;
            inset: 0;
            width: 100vw;
            height: 100vh;
            height: 100dvh;
            background: rgba(0, 0, 0, 0.78);
            backdrop-filter: blur(8px);
            z-index: 1000;
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: max(16px, env(safe-area-inset-top)) 16px max(16px, env(safe-area-inset-bottom));
            box-sizing: border-box;
          }
          .modal-box {
            background: var(--ca-bg);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-lg);
            width: 100%;
            max-width: 440px;
            max-height: 100%;
            overflow-y: auto;
            overscroll-behavior: contain;
            -webkit-overflow-scrolling: touch;
            padding: 20px;
            box-sizing: border-box;
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6);
            display: flex;
            flex-direction: column;
            gap: 14px;
            color: var(--ca-text);
          }
          .modal-box > * {
            flex-shrink: 0;
          }
          .modal-title {
            font-size: var(--ca-fs-lg);
            font-weight: 700;
            display: flex;
            justify-content: space-between;
            align-items: center;
          }
          .modal-desc {
            font-size: var(--ca-fs-xs);
            color: var(--ca-subtext);
            line-height: 1.4;
          }
          .form-group {
            display: flex;
            flex-direction: column;
            gap: 5px;
          }
          .form-label {
            font-size: var(--ca-fs-xs);
            font-weight: 600;
            color: var(--ca-subtext);
          }
          .form-input {
            background: var(--ca-surface-2);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-md);
            padding: 8px 12px;
            min-height: 40px;
            box-sizing: border-box;
            color: var(--ca-text);
            font-size: var(--ca-fs-sm);
            outline: none;
          }
          .form-input:focus {
            border-color: var(--ca-primary-text, var(--ca-primary));
          }

          .dnd-active {
            background: rgba(168, 85, 247, 0.28) !important;
            border-color: var(--ca-purple) !important;
            color: var(--ca-purple) !important;
            font-weight: 700;
          }
          .dsp-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 8px 0;
            border-bottom: 1px solid var(--ca-border);
          }
          .dsp-row:last-child { border-bottom: none; }
          .dsp-label { font-size: var(--ca-fs-sm); font-weight: 600; }
          .dsp-desc { font-size: var(--ca-fs-xs); color: var(--ca-subtext); margin-top: 2px; }

          .media-notice {
            position: absolute;
            top: 44px;
            left: 50%;
            transform: translateX(-50%);
            width: min(92%, 560px);
            z-index: 6;
            padding: 8px 12px;
            border-radius: var(--ca-r-md);
            background: rgba(180, 83, 9, 0.92);
            color: #fff;
            font-size: var(--ca-fs-xs);
            line-height: 1.35;
            text-align: center;
          }
          .door-toast {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(16, 185, 129, 0.96);
            color: white;
            padding: 12px 22px;
            border-radius: 28px;
            font-weight: 700;
            font-size: var(--ca-fs-md);
            box-shadow: 0 8px 28px rgba(0, 0, 0, 0.5);
            z-index: 25;
            pointer-events: none;
          }





          /* History entry: name keeps its room, status/buttons wrap below (v2.11.30) */
          .hist-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; width: 100%; }
          .hist-main { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1 1 170px; }
          .hist-text { min-width: 0; flex: 1; }
          .hist-name { font-weight: 600; font-size: 0.88rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .hist-when { font-size: 0.74rem; color: var(--ca-subtext); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .hist-meta { display: flex; align-items: center; gap: 8px; margin-left: auto; flex-shrink: 0; }

          .history-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-md);
            padding: 8px 12px;
            gap: 10px;
          }

          .ca-summary-box {
            margin-top: 4px;
            padding: 8px 12px;
            background: linear-gradient(135deg, rgba(168, 85, 247, 0.12), rgba(59, 130, 246, 0.10));
            border: 1px solid rgba(168, 85, 247, 0.28);
            border-radius: var(--ca-r-md);
            font-size: var(--ca-fs-xs);
          }

          .ca-summary-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 3px;
          }

          .ca-summary-badge {
            display: inline-flex;
            align-items: center;
            gap: 3px;
            font-weight: 600;
            color: var(--ca-purple);
            font-size: var(--ca-fs-xs);
          }

          .ca-summary-text {
            color: var(--ca-text);
            line-height: 1.35;
            font-style: italic;
          }

          .history-thumb-wrap {
            position: relative;
            width: 44px;
            height: 44px;
            border-radius: var(--ca-r-sm);
            overflow: hidden;
            cursor: pointer;
            border: 1.5px solid var(--ca-border);
            flex-shrink: 0;
            background: #000;
            transition: transform 0.15s ease, border-color 0.15s ease;
          }
          .history-thumb-wrap:hover {
            transform: scale(1.08);
            border-color: var(--ca-blue);
          }
          .history-thumb {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
          }
          .thumb-badge {
            position: absolute;
            bottom: 0;
            right: 0;
            background: rgba(0, 0, 0, 0.65);
            font-size: 0.6rem;
            padding: 1px 3px;
            border-radius: 4px 0 0 0;
            pointer-events: none;
          }
          .history-icon-circle {
            width: 44px;
            height: 44px;
            border-radius: var(--ca-r-sm);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-lg);
            background: var(--ca-surface-2);
            flex-shrink: 0;
          }
          .history-icon-circle.video { background: rgba(59, 130, 246, 0.18); color: var(--ca-blue-text, var(--ca-blue)); }
          .history-icon-circle.audio { background: rgba(16, 185, 129, 0.18); color: var(--ca-green-text, var(--ca-green)); }

          .history-badge {
            font-size: var(--ca-fs-xs);
            padding: 3px 8px;
            border-radius: var(--ca-r-sm);
            font-weight: 600;
          }
          .history-badge.connected { background: rgba(16, 185, 129, 0.18); color: var(--ca-green-text, var(--ca-green)); }
          .history-badge.missed, .history-badge.rejected { background: rgba(245, 158, 11, 0.18); color: var(--ca-amber-text, var(--ca-amber)); }
          .history-badge.no_answer { background: var(--ca-surface-1); color: var(--ca-subtext); }
          .room-pill {
            display: inline-flex; align-items: center; gap: 4px; white-space: nowrap;
            padding: 2px 8px; border-radius: 999px; font-size: 0.68rem; font-weight: 600;
            background: rgba(168, 85, 247, 0.12); color: var(--ca-purple);
            border: 1px solid rgba(168, 85, 247, 0.3);
          }
          .room-pill.green { background: rgba(16, 185, 129, 0.14); color: var(--ca-green); border-color: rgba(16, 185, 129, 0.35); }
          .history-badge.quick_reply { background: rgba(59, 130, 246, 0.18); color: var(--ca-blue-text, var(--ca-blue)); }


          button {
            cursor: pointer;
            border: none;
            outline: none;
            border-radius: var(--ca-r-full);
            padding: 0 16px;
            min-height: 40px;
            font-size: var(--ca-fs-sm);
            font-weight: 600;
            font-family: inherit;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            transition: transform 0.12s ease, background-color 0.15s ease, opacity 0.2s, box-shadow 0.15s ease;
            -webkit-tap-highlight-color: transparent;
          }
          button ha-icon { --mdc-icon-size: 20px; display: inline-flex; pointer-events: none; }
          button:hover:not(:disabled) { filter: brightness(1.08); }
          button:focus-visible { box-shadow: var(--ca-focus); }
          /* Keyboard focus on rows and tiles that act as buttons (D10) */
          [role="button"]:focus-visible { outline: 2px solid var(--ca-primary-text, var(--ca-primary)); outline-offset: 2px; }
          button:active:not(:disabled) { transform: scale(0.96); }
          button:disabled { opacity: 0.45; cursor: default; }

          .btn-video { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); }
          .btn-audio { background: var(--ca-surface-2); color: var(--ca-text); }
          .btn-success { background: var(--ca-green); color: var(--ca-on-accent); }
          .btn-danger { background: var(--ca-red); color: var(--ca-on-accent); }

          .call-modal {
            text-align: center;
            padding: 32px 14px;
          }

          .pulse-ring ha-icon { --mdc-icon-size: 36px; color: var(--ca-primary-text, var(--primary-color)); }
          .pulse-ring.ring-active ha-icon { color: var(--ca-primary-text); --mdc-icon-size: 24px; }
          .pulse-ring {
            width: 72px;
            height: 72px;
            border-radius: 50%;
            background: rgba(59, 130, 246, 0.2);
            margin: 0 auto 18px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 2rem;
            animation: pulse 1.8s infinite;
          }

          .call-modal[role="alertdialog"] { padding: 16px 12px; overflow-wrap: anywhere; }
          .pulse-ring.ring-active {
            width: auto; height: auto; background: transparent; animation: none; margin-bottom: 8px;
          }
          .call-modal[role="alertdialog"] .call-modal-title { font-weight: 500; }
          .call-modal[role="alertdialog"] .call-modal-caller { margin-bottom: 16px; color: var(--secondary-text-color); }
          .call-modal[role="alertdialog"] .consent-buttons button { flex: 1 1 180px; }
          .quick-replies-container { margin-top: 16px; border-top: 1px solid var(--divider-color); padding-top: 12px; }

          @keyframes pulse {
            0% { transform: scale(0.96); box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.4); }
            70% { transform: scale(1.04); box-shadow: 0 0 0 18px rgba(59, 130, 246, 0); }
            100% { transform: scale(0.96); box-shadow: 0 0 0 0 rgba(59, 130, 246, 0); }
          }

          .call-modal-title { font-size: var(--ca-fs-lg); font-weight: 700; margin-bottom: 6px; }
          .call-modal-caller { color: var(--ca-subtext); font-size: var(--ca-fs-md); margin-bottom: 24px; }
          .consent-buttons { display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; }

          .stage {
            position: relative;
            width: 100%;
            height: 390px;
            background: #000;
            border-radius: var(--ca-r-lg);
            overflow: hidden;
          }

          #remoteVideo {
            width: 100%;
            height: 100%;
            object-fit: cover;
          }

          #localVideo {
            position: absolute;
            bottom: 74px;
            right: 14px;
            width: 110px;
            height: 145px;
            border-radius: var(--ca-r-md);
            object-fit: cover;
            border: 2px solid rgba(255, 255, 255, 0.65);
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.6);
            background: #222;
            z-index: 5;
          }

          ${CA_SCREEN_SHARE_CSS}
          #remoteVideo.ca-shared-screen, #localVideo.ca-shared-screen, .conf-video.ca-shared-screen {
            object-fit: contain;
          }
          .stage > .ca-screen-share-status { top: 46px; right: 12px; }
          .conf-tile > .ca-screen-share-status { top: 8px; right: 8px; }
          .stage:has(#remoteVideo.ca-shared-screen) .audio-avatar { display: none; }

          .call-peer {
            position: absolute;
            top: 12px;
            right: 12px;
            max-width: 45%;
            display: flex;
            align-items: center;
            gap: 8px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(10px);
            padding: 5px 12px;
            border-radius: var(--ca-r-lg);
            font-size: var(--ca-fs-xs);
            color: #fff;
            z-index: 6;
          }
          .call-peer-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .call-clock { font-variant-numeric: tabular-nums; opacity: 0.85; }
          .audio-avatar {
            position: absolute;
            inset: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            pointer-events: none;
          }
          .audio-avatar-circle {
            width: 112px;
            height: 112px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #fff;
            font-size: 2.4rem;
            font-weight: 600;
            box-shadow: 0 0 0 10px rgba(255, 255, 255, 0.06), 0 0 0 22px rgba(255, 255, 255, 0.03);
          }
          .ca-dev-box { display: flex; flex-direction: column; gap: 8px; background: var(--ca-surface-2); border: 1px solid var(--ca-border); border-radius: 12px; padding: 12px; }
          .ca-dev-row { display: grid; grid-template-columns: 22px 92px 1fr; align-items: center; gap: 8px; font-size: 0.85rem; font-weight: 600; }
          .ca-dev-row[hidden] { display: none; }
          .ca-ring-row { grid-template-columns: 22px 92px 1fr 40px; }
          .ca-ring-play { width: 40px; height: 40px; border-radius: 50%; border: 1px solid var(--ca-border); background: var(--card-background-color); color: var(--primary-text-color); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; padding: 0; }
          .ca-ring-play.playing { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); border-color: transparent; }
          .ca-ring-own { display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--ca-border); padding-top: 8px; }
          .ca-ring-own-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; font-size: 0.85rem; font-weight: 600; }
          .ca-ring-own-head small { font-weight: 400; color: var(--ca-subtext); }
          .ca-ring-list { display: flex; flex-direction: column; gap: 4px; }
          .ca-ring-item { display: grid; grid-template-columns: 1fr 40px 40px; align-items: center; gap: 6px; font-size: 0.85rem; }
          .ca-ring-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .ca-ring-item .ca-ring-del { color: var(--ca-amber-text); }
          .ca-ring-empty { font-size: 0.78rem; color: var(--ca-subtext); }
          #btnRingUpload { align-self: flex-start; }
          .ca-dev-select { min-width: 0; width: 100%; min-height: 40px; padding: 6px 8px; border-radius: 10px; border: 1px solid var(--ca-border); background: var(--card-background-color); color: var(--primary-text-color); font: inherit; font-weight: 400; }
          .ca-dev-hint { font-size: 0.75rem; color: var(--ca-subtext); }
          .ca-dev-hint[hidden] { display: none; }
          .ca-dev-preview { display: flex; flex-direction: column; gap: 8px; align-items: center; }
          .ca-dev-preview video { width: 100%; max-width: 260px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 10px; background: #000; transform: scaleX(-1); }
          .ca-dev-preview video[hidden] { display: none; }
          .ca-dev-level { width: 100%; height: 8px; border-radius: 4px; background: var(--ca-border); overflow: hidden; }
          .ca-dev-level > div { width: 0%; height: 100%; background: var(--ca-green, #22c55e); transition: width 80ms linear; }
          .ca-dev-actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; }
          @media (max-width: 420px) { .ca-dev-row { grid-template-columns: 22px 1fr; } .ca-dev-row .ca-dev-select { grid-column: 1 / -1; } }
          .ca-dev-menu { position: absolute; left: 50%; bottom: 84px; transform: translateX(-50%); z-index: 12; width: min(320px, calc(100% - 24px)); max-height: calc(100% - 110px); overflow-y: auto; padding: 6px; border-radius: 14px; background: rgba(20, 20, 24, 0.94); backdrop-filter: blur(10px); color: #fff; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4); }
          .ca-dev-head { padding: 8px 10px 4px; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; opacity: 0.7; }
          .ca-dev-item { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 6px 10px; border: none; border-radius: 10px; background: transparent; color: inherit; font: inherit; font-size: 0.85rem; text-align: left; cursor: pointer; --mdc-icon-size: 18px; }
          .ca-dev-item:hover, .ca-dev-item:focus-visible { background: rgba(255, 255, 255, 0.12); outline: none; }
          .ca-dev-item.on { font-weight: 700; }
          .stage .ca-dev-item { justify-content: flex-start; }
          .ca-dev-item:not(.on) ha-icon { visibility: hidden; }
          @media (pointer: fine) { .ca-dev-item { min-height: 34px; } }
          .ca-dev-menu.more { -webkit-mask-image: linear-gradient(#000 calc(100% - 36px), transparent); mask-image: linear-gradient(#000 calc(100% - 36px), transparent); }
          .ca-dev-offer { pointer-events: auto; cursor: pointer; min-height: 40px; display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px; border: none; background: rgba(37, 99, 235, 0.92); color: #fff; font: inherit; font-size: 13px; font-weight: 600; --mdc-icon-size: 16px; }
          .ca-addr-src { color: var(--secondary-text-color); font-weight: 400; }
          .ca-addr-url { word-break: break-all; }
          .ca-addr-note { text-transform: none; letter-spacing: normal; display: inline-flex; align-items: center; gap: 4px; font-weight: 400; color: var(--secondary-text-color); --mdc-icon-size: 14px; }
          .ca-mute-tags {
            position: absolute;
            top: 48px;
            left: 50%;
            transform: translateX(-50%);
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 6px;
            z-index: 6;
            pointer-events: none;
            max-width: calc(100% - 24px);
          }
          .ca-mute-tag, .ca-speak-hint {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 12px;
            border-radius: 999px;
            border: none;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(6px);
            color: #ffffff;
            font: inherit;
            font-size: 13px;
            font-weight: 600;
            --mdc-icon-size: 16px;
          }
          .ca-mute-tag[hidden], .ca-tile-mute[hidden] { display: none !important; }
          .ca-speak-hint {
            pointer-events: auto;
            cursor: pointer;
            min-height: 40px;
            background: var(--ca-amber);
            color: #111;
            animation: ca-speak-pulse 1.2s ease-in-out infinite;
          }
          @keyframes ca-speak-pulse { 50% { transform: scale(1.04); } }
          @media (prefers-reduced-motion: reduce) { .ca-speak-hint { animation: none; } }
          .ca-tile-mute { color: var(--ca-amber); margin-left: 6px; }
          #confCount { white-space: nowrap; }
          .e2ee-tag {
            position: absolute;
            top: 12px;
            left: 12px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(10px);
            padding: 5px 12px;
            border-radius: var(--ca-r-lg);
            font-size: var(--ca-fs-xs);
            color: var(--ca-green);
            display: flex;
            align-items: center;
            gap: 6px;
            z-index: 6;
          }

          .subtitles-box {
            position: absolute;
            bottom: 74px;
            left: 14px;
            right: 135px;
            z-index: 6;
            display: flex;
            flex-direction: column;
            gap: 4px;
            pointer-events: none;
          }

          .transcript-line {
            background: rgba(0, 0, 0, 0.72);
            backdrop-filter: blur(8px);
            padding: 5px 9px;
            border-radius: var(--ca-r-sm);
            font-size: var(--ca-fs-xs);
            line-height: 1.25;
            max-width: fit-content;
          }

          .transcript-line.live { opacity: 0.75; font-style: italic; }
          .transcript-text.original { opacity: 0.7; font-size: 0.85em; }
          .transcript-translation { font-weight: 600; margin-top: 2px; }
          .transcript-status {
            align-self: flex-start;
            background: rgba(0, 0, 0, 0.6);
            color: #e5e7eb;
            padding: 3px 8px;
            border-radius: var(--ca-r-full);
            font-size: 0.7rem;
          }
          .transcript-status.error, .transcript-status.unavailable { color: #fbbf24; }
          .transcript-status.muted { color: #9ca3af; }
          .transcript-line.me { color: #60a5fa; }
          .transcript-line.peer { color: #34d399; }
          .transcript-sender { font-weight: 700; margin-right: 4px; }

          .action-bar {
            position: absolute;
            bottom: 14px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(22, 22, 24, 0.88);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 36px;
            padding: 6px 16px;
            display: flex;
            gap: 12px;
            z-index: 10;
            box-sizing: border-box;
            max-width: calc(100% - 12px);
          }
          /* Seven buttons on a phone: tighter gaps, buttons shrink a bit
             instead of being cut off at the edges (v2.29.1) */
          .action-bar .circle-btn, .action-more .circle-btn { flex: 0 1 44px; min-width: 36px; height: auto; aspect-ratio: 1; }
          .action-bar .circle-btn[hidden], .action-more .circle-btn[hidden] { display: none; }
          .action-bar #btnScreenShare, .action-bar #btnScreenShareAudio { flex: 0 0 44px; min-height: 44px; }
          .action-bar #btnScreenShare.on { background: var(--ca-primary-fill); color: var(--ca-on-accent); }
          .circle-btn.on { background: rgba(255, 255, 255, 0.3); }
          /* Second row above the bar (v2.30.0), may cover the picture */
          .action-more {
            position: absolute;
            bottom: 76px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(22, 22, 24, 0.88);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 30px;
            padding: 6px 12px;
            display: flex;
            gap: 12px;
            z-index: 10;
            box-sizing: border-box;
            max-width: calc(100% - 12px);
          }
          .action-more[hidden] { display: none; }
          .ca-facefx-tray {
            position: absolute;
            bottom: 76px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(15, 23, 42, 0.92);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 22px;
            padding: 6px 8px;
            display: flex;
            align-items: center;
            gap: 6px;
            z-index: 12;
            max-width: calc(100% - 16px);
            overflow-x: auto;
            scrollbar-width: none;
            box-sizing: border-box;
          }
          .ca-facefx-tray::-webkit-scrollbar { display: none; }
          .ca-facefx-tray[hidden] { display: none; }
          .ca-facefx-pill {
            flex: 0 0 auto;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 2px;
            min-width: 50px;
            min-height: 46px;
            padding: 4px 8px;
            border-radius: 14px;
            border: 1px solid transparent;
            background: rgba(255, 255, 255, 0.08);
            color: #fff;
            cursor: pointer;
            font: inherit;
          }
          .ca-facefx-pill span { font-size: 1.25rem; line-height: 1.1; }
          .ca-facefx-pill small { font-size: 0.65rem; color: #e2e8f0; }
          .ca-facefx-pill.on { background: var(--primary-color, #3b82f6); border-color: rgba(255,255,255,0.45); }
          .ca-facefx-close {
            flex: 0 0 auto;
            width: 34px; height: 34px;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.12);
            color: #fff;
            display: flex; align-items: center; justify-content: center;
            border: none; cursor: pointer; padding: 0;
          }
          @media (max-width: 480px) {
            .action-bar, .action-more { gap: 6px; padding: 6px 8px; }
          }

          .circle-btn {
            background: rgba(255, 255, 255, 0.12);
            color: white;
            width: 44px;
            height: 44px;
            border-radius: 50%;
            padding: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-lg);
          }

          .circle-btn.off { background: var(--ca-amber); color: black; }
          .circle-btn.chat-btn { position: relative; }
          .chat-contact-btn, .ca-notify-btn { position: relative; }
          .ca-notify-btn.ca-btn-pulse {
            animation: ca-btn-pulse 1.8s ease-in-out infinite;
          }
          @keyframes ca-btn-pulse {
            0%, 100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--ca-primary) 55%, transparent); }
            50% { box-shadow: 0 0 0 6px transparent; }
          }
          @media (prefers-reduced-motion: reduce) {
            .ca-notify-btn.ca-btn-pulse { animation: none; box-shadow: 0 0 0 2px var(--ca-primary); }
          }
          .chat-badge {
            position: absolute;
            top: -3px;
            right: -3px;
            min-width: 18px;
            height: 18px;
            padding: 0 5px;
            box-sizing: border-box;
            border-radius: 9px;
            background: var(--ca-primary-fill);
            color: var(--ca-on-accent);
            font-size: 11px;
            font-weight: 700;
            line-height: 18px;
            text-align: center;
            box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.6);
          }
          .circle-btn.hangup { background: var(--ca-red); }

          .chat-drawer {
            position: absolute;
            top: 0;
            right: 0;
            width: min(290px, 100%);
            box-sizing: border-box;
            height: 100%;
            background: rgba(18, 19, 21, 0.96);
            backdrop-filter: blur(16px);
            border-left: 1px solid rgba(255, 255, 255, 0.1);
            /* The drawer is always dark, so it brings its own light text (v2.63.7) */
            color: rgba(255, 255, 255, 0.92);
            z-index: 15;
            display: flex;
            flex-direction: column;
            transform: translateX(100%);
            transition: transform 0.26s cubic-bezier(0.16, 1, 0.3, 1);
          }

          .chat-drawer.open { transform: translateX(0); }

          .standalone-chat {
            position: relative;
            min-height: min(620px, 72vh);
            overflow: hidden;
            border-radius: var(--ca-radius);
            border: 1px solid var(--ca-border);
            background: var(--ca-bg);
          }
          .standalone-chat .chat-drawer {
            position: relative;
            top: 0;
            width: 100%;
            height: min(620px, 72vh);
            transform: none;
            border: 0;
          }

          .chat-top {
            padding: 12px 16px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-weight: 600;
            font-size: var(--ca-fs-sm);
          }

          .chat-top.compact { justify-content: flex-start; gap: 6px; padding: 6px 10px 6px 4px; }
          .chat-top.compact .chat-back { background: none; color: white; min-width: 40px; min-height: 40px; padding: 0; border-radius: 50%; }
          .chat-top-title { min-width: 0; display: flex; flex-direction: column; }
          .chat-top-name { font-size: var(--ca-fs-md); font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .chat-top-sub { font-size: var(--ca-fs-xs); font-weight: 500; color: var(--ca-green); display: flex; align-items: center; gap: 3px; }
          .chat-list {
            flex: 1;
            padding: 12px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 8px;
          }

          .chat-bubble {
            max-width: 84%;
            padding: 8px 12px;
            border-radius: var(--ca-r-md);
            font-size: var(--ca-fs-sm);
          }

          .chat-bubble.outgoing {
            background: var(--ca-primary-fill, var(--ca-primary));
            align-self: flex-end;
            color: white;
          }

          .chat-bubble.incoming {
            background: rgba(255, 255, 255, 0.12);
            align-self: flex-start;
            color: inherit;
          }

          .chat-sender { font-size: 0.7rem; opacity: 0.7; margin-bottom: 3px; }
          .ca-msg-badge {
            display: inline-flex;
            align-items: center;
            gap: 3px;
            padding: 1px 6px;
            border-radius: var(--ca-r-full);
            font-size: 0.65rem;
            font-weight: 600;
            margin-right: 4px;
            vertical-align: middle;
          }
          .ca-badge-telegram {
            background: rgba(14, 165, 233, 0.22);
            color: var(--ca-sky);
            border: 1px solid rgba(14, 165, 233, 0.35);
          }
          .ca-badge-whatsapp {
            background: rgba(37, 211, 102, 0.22);
            color: #25D366;
            border: 1px solid rgba(37, 211, 102, 0.35);
          }
          .ca-badge-signal {
            background: rgba(58, 118, 240, 0.22);
            color: var(--ca-blue);
            border: 1px solid rgba(58, 118, 240, 0.35);
          }
          .ca-badge-system {
            background: rgba(234, 179, 8, 0.22);
            color: var(--ca-amber);
            border: 1px solid rgba(234, 179, 8, 0.35);
          }
          .chat-img { width: 100%; border-radius: var(--ca-r-sm); margin-top: 4px; cursor: zoom-in; display: block; }
          .chat-video { width: 100%; max-height: 260px; border-radius: var(--ca-r-sm); margin-top: 4px; display: block; background: #000; }
          .chat-audio { width: 100%; min-width: 200px; height: 40px; margin-top: 4px; display: block; }
          .chat-media-meta { font-size: 0.78rem; opacity: 0.85; margin-top: 2px; }
          .chat-media-note { font-size: 0.82rem; font-style: italic; opacity: 0.8; margin-top: 4px; }
          .chat-dl { display: inline-block; font-size: 0.78rem; margin-top: 4px; color: inherit; opacity: 0.85; }
          /* WhatsApp-style input row (v2.50.3) */
          .chat-bottom.wa { gap: 6px; padding: 8px; }
          .chat-bottom .chat-round {
            flex: 0 0 auto; width: 42px; height: 42px; min-width: 42px; min-height: 42px; padding: 0;
            border-radius: 999px; border: none; display: inline-flex; align-items: center; justify-content: center; gap: 4px; cursor: pointer;
          }
          .chat-bottom .chat-round.ghost { background: rgba(255, 255, 255, 0.1); color: white; }
          .chat-bottom .chat-round.main { background: var(--ca-green, #22c55e); color: white; }
          .chat-bottom .chat-round.main.rec { background: var(--ca-primary-fill); width: auto; padding: 0 12px; }
          .chat-bottom .chat-round ha-icon { --mdc-icon-size: 22px; }
          .chat-bottom.wa.has-text:not(.recording) #btnVoice,
          .chat-bottom.wa:not(.has-text) #btnSend,
          .chat-bottom.wa.recording #btnSend { display: none; }
          .chat-field {
            flex: 1; min-width: 0; display: flex; align-items: center;
            background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 999px;
            padding-right: 4px;
          }
          .chat-field:focus-within { border-color: var(--primary-color, #3b82f6); }
          .chat-bottom .chat-field input[type="text"] { background: none; border: none; border-radius: 999px; padding: 7px 4px 7px 14px; }
          .chat-bottom .chat-field-btn {
            flex: 0 0 auto; background: none; border: none; color: rgba(255, 255, 255, 0.75);
            min-width: 36px; min-height: 36px; padding: 0; border-radius: 50%; cursor: pointer;
          }
          .chat-bottom .chat-field-btn[hidden] { display: none; }
          .chat-bottom .chat-field-btn.rec { color: var(--ca-green); }
          .chat-plus-menu {
            display: flex; flex-direction: column; gap: 2px; margin: 0 8px 6px; padding: 6px;
            border-radius: 14px; background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14);
          }
          .chat-plus-menu[hidden] { display: none; }
          .chat-plus-menu button {
            display: flex; align-items: center; justify-content: flex-start; gap: 12px; min-height: 44px; padding: 0 12px; border: none; border-radius: 10px;
            background: none; color: white; font-size: var(--ca-fs-sm); text-align: left; cursor: pointer;
          }
          .chat-plus-menu button:hover { background: rgba(255, 255, 255, 0.08); }
          .chat-plus-menu ha-icon { color: var(--ca-primary, var(--primary-color)); }
          #btnVoice .rec-clock { font-size: 0.8rem; font-variant-numeric: tabular-nums; }
          .chat-img:focus-visible { outline: 2px solid var(--ca-primary); outline-offset: 2px; }
          .chat-failed { margin-top: 4px; font-size: var(--ca-fs-xs); color: var(--error-color, #f87171); }

          .chat-bottom {
            padding: 10px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            display: flex;
            gap: 8px;
            align-items: center;
          }

          .chat-bottom input[type="text"] {
            flex: 1;
            min-width: 0;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: var(--ca-r-lg);
            padding: 7px 12px;
            min-height: 40px;
            box-sizing: border-box;
            color: white;
            outline: none;
            font-size: var(--ca-fs-sm);
          }

          .chat-empty {
            margin: auto;
            padding: 16px;
            text-align: center;
            font-size: var(--ca-fs-sm);
            color: rgba(255, 255, 255, 0.55);
          }

          .chat-bottom input[type="text"]:focus {
            border-color: var(--primary-color, #3b82f6);
          }

          /* Touch targets in the call chat (v2.11.27) */
          .chat-top button,
          .chat-bottom button {
            min-width: 40px;
            min-height: 40px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
          }

          /* iOS zooms into inputs below 16px */
          @media (pointer: coarse) {
            .chat-bottom input[type="text"] { font-size: 16px; }
          }

          /* Multi-Party Conference Grid Layout */
          .conference-stage {
            position: relative;
            width: 100%;
            height: 560px;
            background: #0d0f12;
            border-radius: var(--ca-radius);
            overflow: hidden;
            display: flex;
            flex-direction: column;
          }
          .conference-grid {
            flex: 1;
            display: grid;
            gap: 8px;
            padding: 8px;
            box-sizing: border-box;
            width: 100%;
            height: 100%;
            /* Room for the lock tag on top and the action bar below */
            padding: 44px 8px 84px;
          }
          .conference-grid.count-1 {
            grid-template-columns: 1fr;
            grid-template-rows: 1fr;
          }
          .conference-grid.count-2 {
            grid-template-columns: 1fr 1fr;
            grid-template-rows: 1fr;
          }
          @media (max-width: 600px) {
            .conference-grid.count-2 {
              grid-template-columns: 1fr;
              grid-template-rows: 1fr 1fr;
            }
          }
          .conference-grid.count-3,
          .conference-grid.count-4 {
            grid-template-columns: 1fr 1fr;
            grid-template-rows: 1fr 1fr;
          }
          .conference-grid.count-5,
          .conference-grid.count-6 {
            grid-template-columns: 1fr 1fr 1fr;
            grid-template-rows: 1fr 1fr;
          }
          .conf-tile {
            position: relative;
            background: #14171c;
            border-radius: var(--ca-r-md);
            overflow: hidden;
            border: 1.5px solid rgba(255, 255, 255, 0.08);
            display: flex;
            align-items: center;
            justify-content: center;
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
          }
          /* The own tile is a normal grid tile, not the 1:1 call's
             corner preview (v2.11.44) */
          .conf-local-tile #localVideo {
            position: absolute;
            inset: 0;
            width: 100%;
            height: 100%;
            border: none;
            border-radius: 0;
            box-shadow: none;
          }
          .conf-diag {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            max-width: 85%;
            text-align: center;
            font-size: 11px;
            line-height: 1.35;
            white-space: pre-line;
            word-break: break-word;
            color: rgba(255, 255, 255, 0.8);
            background: rgba(0, 0, 0, 0.45);
            padding: 6px 8px;
            border-radius: 8px;
            pointer-events: none;
          }
          .conf-video {
            /* Absolute: Safari does not resolve 100% height inside grid tiles */
            position: absolute;
            inset: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
            background: #14171c;
          }
          .circle-btn.tx-on {
            background: var(--ca-primary-fill, var(--primary-color));
            color: var(--text-primary-color, #fff);
          }
          .tx-log-btn {
            position: absolute;
            top: 52px;
            right: 12px;
            z-index: 8;
            display: inline-flex;
            align-items: center;
            gap: 5px;
            min-height: 32px;
            padding: 0 12px;
            border-radius: var(--ca-r-full, 999px);
            border: 1px solid rgba(255, 255, 255, 0.25);
            background: rgba(0, 0, 0, 0.65);
            color: #fff;
            font-size: 0.8rem;
            font-weight: 600;
            cursor: pointer;
          }
          .tx-log-btn ha-icon { --mdc-icon-size: 16px; }
          .tx-rec-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ca-green); animation: tx-rec 1.6s ease-in-out infinite; }
          @keyframes tx-rec { 50% { opacity: 0.35; } }

          .tx-consent {
            position: absolute;
            left: 50%;
            top: 50%;
            transform: translate(-50%, -50%);
            z-index: 20;
            width: min(92%, 420px);
            box-sizing: border-box;
            background: rgba(20, 22, 28, 0.94);
            color: #fff;
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 16px;
            padding: 14px 16px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
            font-size: 0.9rem;
            line-height: 1.4;
          }
          .tx-consent-text { display: flex; gap: 10px; align-items: flex-start; }
          .tx-consent-actions {
            display: flex;
            justify-content: flex-end;
            gap: 10px;
            margin-top: 12px;
          }
          .tx-consent-actions button {
            min-height: 44px;
            padding: 0 18px;
            border-radius: 22px;
            border: none;
            font: inherit;
            font-weight: 600;
            cursor: pointer;
          }
          .tx-no { background: rgba(255, 255, 255, 0.12); color: #fff; }
          .tx-yes { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); }
          .ca-unmute {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            z-index: 5;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            min-height: 44px;
            padding: 8px 16px;
            border: none;
            border-radius: 22px;
            background: rgba(0, 0, 0, 0.7);
            color: #fff;
            font: inherit;
            cursor: pointer;
          }
          .conf-tile-badge {
            position: absolute;
            bottom: 8px;
            left: 8px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(6px);
            color: #ffffff;
            font-size: var(--ca-fs-xs);
            font-weight: 600;
            padding: 3px 8px;
            border-radius: var(--ca-r-sm);
            border: 1px solid rgba(255, 255, 255, 0.12);
            pointer-events: none;
            z-index: 2;
          }
          .conf-tile-audio {
            position: absolute;
            bottom: 8px;
            right: 8px;
            display: flex;
            align-items: center;
            gap: 4px;
            padding: 2px 6px;
            border-radius: 14px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(6px);
            border: 1px solid rgba(255, 255, 255, 0.14);
            z-index: 3;
          }
          .conf-tile-vol-btn {
            background: none;
            border: none;
            color: #fff;
            padding: 2px;
            cursor: pointer;
            display: flex;
            align-items: center;
            --mdc-icon-size: 16px;
          }
          .conf-tile-slider {
            width: 54px;
            accent-color: var(--ca-accent, #3b82f6);
            cursor: pointer;
          }
          @keyframes pulse-green-border {
            0% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.6); }
            70% { box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
            100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
          }

          /* ---------- Home layout v2.11.51 (WashData-style tabs) ---------- */
          .dnd-label { display: none; }
          .ca-tabs {
            display: flex;
            gap: 2px;
            margin: 0 -18px 14px;
            padding: 0 14px;
            border-bottom: 1px solid var(--ca-border);
            overflow-x: auto;
            scrollbar-width: none;
          }
          #btnNavSettings { min-height: 44px; flex-shrink: 0; }
          .ca-set-row:has(#btnNavSettings) .ca-set-text { overflow-wrap: anywhere; }
          .ca-dialog:has(.ca-nav-editor) { box-sizing: border-box; width: min(100%, 520px); max-height: 100%; overflow: auto; }
          .ca-dialog:has(.ca-nav-editor) .ca-dialog-actions button { min-height: 44px; }
          .ca-nav-editor { overflow: auto; }
          .ca-nav-list { padding: 0; margin: 0 0 8px; }
          @media (max-width: 420px) {
            .ca-dialog:has(.ca-nav-editor) { padding: 12px; }
          }
          .ca-nav-list .ca-set-row { gap: 4px; padding: 4px 0; overflow-wrap: anywhere; }
          .ca-nav-editor .chip-btn { min-width: 44px; min-height: 44px; padding: 0 6px; }
          .ca-nav-editor [aria-checked=true] { color: var(--ca-primary-text); border-color: currentColor; }
          .ca-tab.ca-dragging { opacity: .55; cursor: grabbing; }
          .ca-tab.ca-insert { box-shadow: inset 3px 0 var(--ca-primary); }
          .ca-tab.ca-temporary { background-color: color-mix(in srgb, var(--ca-primary) 16%, transparent); }
          @media (prefers-reduced-motion: no-preference) {
            .ca-tab.ca-temporary { animation: ca-nav-pulse 1.6s ease-in-out infinite; }
            @keyframes ca-nav-pulse { 50% { background-color: color-mix(in srgb, var(--ca-primary) 34%, transparent); } }
          }
          .ca-tabs::-webkit-scrollbar { display: none; }
          .ca-tab {
            flex: 0 0 auto;
            background: none;
            border-radius: 0;
            min-height: 44px;
            min-width: 44px;
            user-select: none;
            -webkit-touch-callout: none;
            padding: 0 12px;
            color: var(--ca-subtext);
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            border-bottom: 2px solid transparent;
            white-space: nowrap;
          }
          .ca-tab ha-icon { --mdc-icon-size: 18px; }
          .ca-tab:hover:not(:disabled) { color: var(--ca-text); filter: none; }
          .ca-tab.active { color: var(--ca-primary-text, var(--ca-primary)); border-bottom-color: var(--ca-primary-text, var(--ca-primary)); }
          #tabXplora.ca-xplora-unread:not(.active),
          #tabPhone.ca-phone-unread:not(.active) {
            color: var(--ca-primary-text);
            border-bottom-color: var(--ca-primary-text);
            background-color: color-mix(in srgb, var(--ca-primary) 12%, transparent);
          }
          .ca-tab.ca-camera-ringing {
            background: color-mix(in srgb, var(--ca-amber) 22%, transparent);
            color: var(--ca-amber-text);
            border-bottom-color: var(--ca-amber-text);
          }
          .ca-tab-icon { margin-left: auto; padding: 0 10px; }
          .tab-count { display: none; }
          @container (max-width: 430px) {
            .ca-tabs { flex-wrap: nowrap; overflow-x: auto; gap: 0; margin: 0 -18px 14px; padding: 0 6px; }
            .ca-tab { position: relative; flex: 1 1 0; min-width: 44px; min-height: 44px; padding: 0; }
            .ca-tab-icon { margin-left: 0; }
            .ca-tab .tab-label {
              position: absolute;
              width: 1px;
              height: 1px;
              padding: 0;
              overflow: hidden;
              clip-path: inset(50%);
              white-space: nowrap;
            }
            .tab-count:not(:empty) {
              display: block;
              position: absolute;
              top: 2px;
              left: calc(50% + 7px);
              min-width: 14px;
              padding: 1px 3px;
              border-radius: 9px;
              background: var(--ca-primary-fill);
              color: var(--ca-on-accent);
              font-size: 0.6rem;
              line-height: 1.2;
              letter-spacing: 0;
            }
          }
          .ca-pane { display: flex; flex-direction: column; gap: 10px; }
          .ca-camera-view { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; }
          .ca-camera-view .doorbell-media {
            position: relative; aspect-ratio: 16 / 9;
            background: var(--ca-surface-2); overflow: hidden; border-radius: var(--ca-r-md);
          }
          .ca-camera-view .doorbell-media:fullscreen { width: 100%; height: 100%; border-radius: 0; }
          .ca-camera-view .doorbell-poster, .ca-camera-view .doorbell-player,
          .ca-camera-view .doorbell-player > * {
            display: block; position: absolute; inset: 0; width: 100%; height: 100%;
          }
          .ca-camera-view .doorbell-poster { object-fit: contain; }
          .ca-camera-view .doorbell-player { opacity: 0; pointer-events: none; }
          .ca-camera-view .doorbell-media[data-phase="live"] .doorbell-player { opacity: 1; }
          .ca-camera-view .doorbell-media[data-phase="live"] .doorbell-poster { opacity: 0; }
          .ca-camera-view .doorbell-status {
            position: absolute; bottom: 8px; left: 8px; max-width: calc(100% - 16px);
            padding: 5px 9px; border-radius: var(--ca-r-md);
            background: var(--ca-bg); color: var(--ca-text); font-size: var(--ca-fs-sm);
          }
          .ca-camera-view .doorbell-play {
            margin: -5px -9px; padding: 5px 9px; min-height: 44px; min-width: 44px;
            border: 0; border-radius: inherit; background: transparent; color: inherit;
            font: inherit; text-decoration: underline; cursor: pointer;
          }
          .ca-camera-view .doorbell-play[hidden] { display: none; }
          ${CA_CAMERA_CSS}
          #cameraFullscreen {
            position: absolute; top: 8px; right: 8px; width: 44px; height: 44px;
            border: 0; border-radius: var(--ca-r-sm); background: #000a; color: white; cursor: pointer;
          }
          #cameraResume { min-height: 44px; }
          #cameraResume[hidden] { display: none; }
          .ca-camera-history { padding: 0 10px; }
          .ca-camera-history summary.ca-section-title {
            display: list-item; margin: 0; cursor: pointer; min-height: 44px; line-height: 44px;
          }
          .ca-camera-events { width: 100%; border-collapse: collapse; font-size: 0.9em; }
          .ca-camera-events :is(th, td) { text-align: start; padding: 6px 3px; overflow-wrap: anywhere; }
          .ca-camera-events th[scope=rowgroup] { background: var(--secondary-background-color); }
          .ca-camera-events td { border-bottom: 1px solid var(--divider-color); }
          .ca-camera-events time { white-space: nowrap; }
          .ca-camera-events time, .ca-camera-history-status { color: var(--ca-subtext); }
          .ca-section-title {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 8px 2px -2px;
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: var(--ca-subtext);
          }
          .ca-link {
            background: none;
            min-height: 28px;
            padding: 0 4px;
            color: var(--ca-primary-text, var(--ca-primary));
            font-size: 0.72rem;
            letter-spacing: 0.04em;
            text-transform: none;
          }
          #setPanel-help .chip-btn {
            display: inline-flex; align-items: center; box-sizing: border-box;
            min-height: 44px; min-width: 44px; text-decoration: none; font-weight: 600;
          }
          .ca-quick { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
          @container (max-width: 380px) {
            /* Smaller icons instead of none on phones (v2.58.5) */
            .card-box .ca-quick { gap: 8px; }
            .card-box .ca-quick-tile { grid-template-columns: 1fr; row-gap: 2px; padding: 10px 12px; align-items: start; align-content: start; }
            .card-box .ca-quick-icon { grid-row: auto; width: 32px; height: 32px; border-radius: 10px; margin-bottom: 4px; --mdc-icon-size: 20px; }
            #cardTitle { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
            .ca-title-stack { flex-direction: column; align-items: flex-start; gap: 2px; }
            .ca-version { padding: 0; background: none; font-size: 0.68rem; }
            .header { flex-wrap: nowrap; }
            .logo-wrap { font-size: var(--ca-fs-md); }
            .header-actions { flex-wrap: nowrap; }
            .station-badge { max-width: 140px; overflow: hidden; text-overflow: ellipsis; }
          }
          .ca-quick-tile {
            display: grid;
            grid-template-columns: 40px 1fr;
            grid-template-rows: auto auto;
            column-gap: 10px;
            align-items: center;
            justify-content: stretch;
            text-align: left;
            padding: 12px;
            min-height: 64px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            color: var(--ca-text);
          }
          .ca-quick-icon {
            grid-row: span 2;
            width: 40px;
            height: 40px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: color-mix(in srgb, var(--ca-primary) 18%, transparent);
            color: var(--ca-primary-text, var(--ca-primary));
          }
          .ca-quick-tile.conf .ca-quick-icon { background: color-mix(in srgb, var(--ca-green) 18%, transparent); color: var(--ca-green); }
          .ca-quick-tile.live { border-color: var(--ca-green); animation: pulse-green-border 2s infinite; }
          .ca-quick-title { font-size: 0.88rem; font-weight: 700; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .ca-quick-sub { font-size: 0.72rem; font-weight: 500; line-height: 1.3; color: var(--ca-subtext); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
          .ca-list { display: flex; flex-direction: column; gap: 8px; }
          .ca-automation-group { display: flex; flex-direction: column; gap: 8px; }
          .ca-automation-heading {
            display: flex;
            align-items: center;
            gap: 7px;
            margin: 14px 2px 0;
            color: var(--ca-text);
            font-size: 0.82rem;
            font-weight: 700;
          }
          .ca-automation-heading ha-icon { --mdc-icon-size: 17px; color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-automation-row { align-items: flex-start; flex-wrap: wrap; }
          .ca-automation-row .ca-row-main { min-width: min(250px, 100%); }
          .ca-automation-state {
            width: 9px;
            height: 9px;
            margin-top: 7px;
            border-radius: 50%;
            background: var(--ca-muted);
            box-shadow: 0 0 0 4px color-mix(in srgb, var(--ca-muted) 12%, transparent);
            flex-shrink: 0;
          }
          .ca-automation-state.on {
            background: var(--ca-green);
            box-shadow: 0 0 0 4px color-mix(in srgb, var(--ca-green) 12%, transparent);
          }
          .ca-automation-badges { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 5px; }
          .ca-automation-badge {
            display: inline-flex;
            align-items: center;
            min-height: 19px;
            padding: 1px 7px;
            border-radius: 999px;
            background: color-mix(in srgb, var(--ca-primary) 12%, transparent);
            color: var(--ca-primary-text, var(--ca-primary));
            font-size: 0.65rem;
            font-weight: 700;
          }
          .ca-automation-badge.off { background: var(--ca-surface-2); color: var(--ca-subtext); }
          .ca-automation-actions { display: flex; gap: 6px; margin-left: auto; flex-wrap: wrap; justify-content: flex-end; }
          .ca-automation-actions button, .ca-automation-actions a { min-height: 34px; padding: 0 10px; border-radius: 10px; font-size: 0.72rem; text-decoration: none; }
          .ca-automation-actions .edit {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: var(--ca-primary-fill, var(--ca-primary));
            color: var(--ca-on-accent);
            font-weight: 700;
          }
          .ca-automation-actions .ghost { background: var(--ca-surface-2); color: var(--ca-text); }
          .ca-automation-actions .danger { background: color-mix(in srgb, var(--ca-amber) 14%, transparent); color: var(--ca-amber-text); }
          .ca-automation-starters {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 8px;
          }
          .ca-automation-starter {
            display: grid;
            grid-template-columns: 34px 1fr;
            align-items: center;
            min-height: 58px;
            padding: 9px 11px;
            text-align: left;
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            color: var(--ca-text);
          }
          .ca-automation-starter > ha-icon { grid-row: span 2; --mdc-icon-size: 21px; color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-automation-starter strong { font-size: 0.8rem; line-height: 1.25; }
          .ca-automation-starter small { margin-top: 2px; font-size: 0.69rem; line-height: 1.3; color: var(--ca-subtext); font-weight: 500; }
          .ca-automation-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
          .ca-automation-foot a { color: var(--ca-primary-text, var(--ca-primary)); font-size: 0.76rem; font-weight: 700; }
          @container (max-width: 520px) {
            .ca-automation-actions { width: 100%; margin-left: 21px; justify-content: flex-start; }
            .ca-automation-actions a { flex: 1; }
          }
          .ca-row {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 8px 8px 8px 14px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
          }
          .ca-row.room { border-color: rgba(168, 85, 247, 0.4); }
          .ca-row-main { flex: 1; min-width: 0; }
          .ca-row-name { font-weight: 600; font-size: 0.92rem; display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ca-row-sub { font-size: 0.74rem; color: var(--ca-subtext); margin-top: 1px; }
          .ph-note { color: var(--primary-text-color); white-space: normal; overflow-wrap: anywhere; margin-top: 3px; }
          .ca-row-actions { display: flex; gap: 6px; flex-shrink: 0; }
          .ca-row-more { display: none; }
          @container (max-width: 520px) {
            .ca-row-actions.collapsible > .ca-row-more { display: inline-flex; align-items: center; justify-content: center; order: 99; }
            .ca-row-actions.collapsible:not(.open) > :not(.ca-row-more) { display: none; }
            .ca-row:has(.ca-row-actions.open) { flex-wrap: wrap; }
            .ca-row-actions.open { flex-basis: 100%; justify-content: flex-end; flex-wrap: wrap; padding-top: 4px; }
          }
          .ca-icon-btn {
            width: 42px;
            height: 42px;
            min-height: 42px;
            padding: 0;
            border-radius: 50%;
            background: var(--ca-surface-2);
            color: var(--ca-text);
          }
          .ca-icon-btn.primary { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); }
          .ca-icon-btn.ghost { background: none; color: var(--ca-subtext); width: 36px; height: 36px; min-height: 36px; }
          .ca-icon-btn.ghost:hover:not(:disabled) { background: var(--ca-surface-2); color: var(--ca-text); }
          .ca-empty {
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 6px;
            padding: 28px 12px;
            text-align: center;
            color: var(--ca-subtext);
            font-size: 0.85rem;
          }
          .ca-empty ha-icon { --mdc-icon-size: 32px; opacity: 0.6; }
          .ca-empty small { font-size: 0.74rem; color: var(--ca-subtext); }
          .ca-note {
            display: flex;
            gap: 10px;
            align-items: flex-start;
            padding: 10px 12px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            font-size: 0.78rem;
            line-height: 1.4;
            color: var(--ca-subtext);
          }
          .ca-note ha-icon { --mdc-icon-size: 18px; flex-shrink: 0; color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-note.warn { background: color-mix(in srgb, var(--ca-amber) 14%, transparent); color: var(--ca-text); }
          .ca-note.warn ha-icon { color: var(--ca-amber); }
          /* Chat extras (v2.50.0) */
          .chat-bubble { position: relative; }
          .chat-react-btn {
            position: absolute; top: 4px; width: 30px; height: 30px; min-width: 30px; min-height: 30px; padding: 0;
            border-radius: 50%; border: 1px solid var(--ca-border); background: var(--ca-surface, var(--card-background-color));
            color: var(--ca-muted); display: inline-flex; align-items: center; justify-content: center;
            opacity: 0; transition: opacity .15s; cursor: pointer;
          }
          .chat-react-btn ha-icon { --mdc-icon-size: 17px; }
          .chat-bubble.outgoing .chat-react-btn { left: -36px; }
          .chat-bubble.incoming .chat-react-btn { right: -36px; }
          .chat-bubble:hover .chat-react-btn, .chat-react-btn:focus-visible { opacity: 1; }
          @media (hover: none) { .chat-react-btn { opacity: .55; } }
          .chat-reactions { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
          .chat-reaction {
            border: 1px solid var(--ca-border); background: var(--ca-surface, var(--card-background-color));
            border-radius: 999px; padding: 1px 7px; font-size: .85rem; line-height: 1.4; cursor: pointer; color: var(--ca-text);
          }
          .chat-reaction span { font-size: .72rem; color: var(--ca-muted); }
          .chat-reaction.mine { border-color: var(--ca-primary-text, var(--ca-primary)); background: color-mix(in srgb, var(--ca-primary) 14%, transparent); }
          .chat-menu {
            flex-shrink: 0; width: min(280px, 92%); margin: -2px 0 8px; border-radius: 16px; overflow: hidden;
            background: var(--ca-surface, var(--card-background-color, #1f2128)); border: 1px solid var(--ca-border, rgba(255,255,255,.14));
            box-shadow: 0 8px 24px rgba(0,0,0,.35); color: var(--ca-text, white);
          }
          .chat-menu.outgoing { margin-left: auto; }
          .chat-menu-reacts { display: flex; justify-content: space-between; padding: 6px 8px; border-bottom: 1px solid var(--ca-border, rgba(255,255,255,.14)); }
          .chat-menu-reacts button { font-size: 1.35rem; min-width: 38px; min-height: 40px; border: none; background: none; border-radius: 50%; cursor: pointer; padding: 0; }
          .chat-menu-reacts button.mine, .chat-menu-reacts button:hover { background: color-mix(in srgb, var(--ca-primary, #3b82f6) 18%, transparent); }
          .chat-menu-acts { display: flex; flex-direction: column; padding: 4px; }
          .chat-menu-acts button {
            display: flex; align-items: center; justify-content: flex-start; gap: 12px; min-height: 44px; padding: 0 12px;
            border: none; background: none; color: inherit; border-radius: 10px; font-size: .92rem; text-align: left; cursor: pointer;
          }
          .chat-menu-acts button:hover, .chat-menu-acts button:focus-visible { background: rgba(127,127,127,.15); }
          .chat-menu-acts button.danger { color: var(--ca-amber-text); }
          .chat-menu-acts ha-icon { --mdc-icon-size: 20px; opacity: .85; }
          .chat-bubble { -webkit-touch-callout: none; }
          .chat-bubble .chat-text { -webkit-user-select: text; user-select: text; }
          .chat-bubble.flash { animation: ca-flash 1.2s ease; }
          @keyframes ca-flash { 0%, 100% { box-shadow: none; } 30% { box-shadow: 0 0 0 3px var(--ca-primary, #3b82f6); } }
          .chat-quote {
            display: flex; flex-direction: column; gap: 1px; margin: 4px 0; padding: 4px 8px; border-left: 3px solid var(--ca-primary, #3b82f6);
            border-radius: 6px; background: rgba(0,0,0,.18); font-size: .8rem; cursor: pointer; max-width: 100%;
          }
          .chat-quote b { color: var(--ca-primary, #60a5fa); font-weight: 600; }
          .chat-bubble.outgoing .chat-quote { border-left-color: rgba(255,255,255,.8); background: rgba(0,0,0,.2); }
          .chat-bubble.outgoing .chat-quote b { color: inherit; }
          .chat-quote span { opacity: .85; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
          .chat-deleted { font-style: italic; opacity: .7; display: flex; align-items: center; gap: 4px; }
          .chat-pinned {
            position: sticky; top: -12px; z-index: 3; margin: -12px -12px 4px; padding: 8px 14px; display: flex; align-items: center; gap: 8px;
            background: rgba(30, 32, 38, 0.97); border-bottom: 1px solid rgba(255,255,255,.1); font-size: .82rem; cursor: pointer; flex-shrink: 0;
          }
          .chat-pinned span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .chat-pinned ha-icon { color: var(--ca-primary, #60a5fa); }
          .chat-fwd { font-size: .72rem; font-style: italic; opacity: .7; display: flex; align-items: center; gap: 3px; }
          .chat-reply-bar {
            display: flex; align-items: center; gap: 8px; margin: 0 8px; padding: 6px 6px 6px 10px; border-left: 3px solid var(--ca-primary, #3b82f6);
            border-radius: 10px; background: rgba(255,255,255,.08); color: white;
          }
          .chat-reply-bar[hidden] { display: none; }
          .chat-reply-text { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: .8rem; }
          .chat-reply-text b { color: var(--ca-primary, #60a5fa); }
          .chat-reply-text span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; opacity: .85; }
          .chat-reply-bar button { background: none; border: none; color: inherit; min-width: 36px; min-height: 36px; border-radius: 50%; cursor: pointer; }
          .chat-react-bar {
            display: flex; gap: 2px; padding: 4px 6px; margin: -2px 0 6px; width: max-content; max-width: 100%;
            border-radius: 999px; background: var(--ca-surface, var(--card-background-color)); border: 1px solid var(--ca-border);
            box-shadow: 0 4px 14px rgba(0,0,0,.25);
          }
          .chat-react-bar.outgoing { margin-left: auto; }
          .chat-react-bar button {
            font-size: 1.35rem; min-width: 40px; min-height: 40px; border: none; background: none; border-radius: 50%; cursor: pointer; padding: 0;
          }
          .chat-react-bar button:hover, .chat-react-bar button.mine { background: color-mix(in srgb, var(--ca-primary) 18%, transparent); }
          .chat-via { --mdc-icon-size: 13px; opacity: .7; vertical-align: -1px; }
          .chat-activity { min-height: 0; padding: 0 12px; font-size: .78rem; color: var(--ca-muted); }
          .chat-activity:not(:empty) { padding: 3px 12px; }
          .chat-activity-item { display: inline-flex; align-items: center; gap: 4px; margin-right: 10px; }
          .chat-activity-item.speaking { color: var(--ca-green, var(--ca-primary)); }
          .chat-dots { display: inline-flex; gap: 2px; margin-left: 2px; }
          .chat-dots i { width: 4px; height: 4px; border-radius: 50%; background: currentColor; animation: ca-dot 1.2s infinite ease-in-out; }
          .chat-dots i:nth-child(2) { animation-delay: .2s; }
          .chat-dots i:nth-child(3) { animation-delay: .4s; }
          @keyframes ca-dot { 0%, 80%, 100% { opacity: .25; transform: translateY(0); } 40% { opacity: 1; transform: translateY(-2px); } }
          @media (prefers-reduced-motion: reduce) { .chat-dots i { animation: none; } }
          .chat-emoji-panel {
            display: grid; grid-template-columns: repeat(auto-fill, minmax(38px, 1fr)); gap: 2px;
            max-height: 168px; overflow-y: auto; padding: 6px 8px; border-top: 1px solid var(--ca-border);
          }
          .chat-emoji-panel[hidden] { display: none; }
          .chat-emoji-panel button { font-size: 1.3rem; min-height: 40px; border: none; background: none; border-radius: 8px; cursor: pointer; padding: 0; }
          .chat-emoji-panel button:hover { background: color-mix(in srgb, var(--ca-primary) 14%, transparent); }
          #btnDictate.rec { color: var(--ca-green); }
          /* A direct chat fills the card and follows the theme. Only the drawer over a
             video call stays dark. */
          .standalone-chat {
            --chat-line: var(--divider-color, var(--ca-border));
            --chat-fill: color-mix(in srgb, var(--ca-text) 8%, transparent);
            --chat-sub: color-mix(in srgb, var(--secondary-text-color) 80%, var(--ca-text));
          }
          .standalone-chat .chat-drawer { background: var(--ca-bg); color: var(--ca-text); backdrop-filter: none; }
          .standalone-chat .chat-top, .standalone-chat .chat-bottom { border-color: var(--chat-line); }
          .standalone-chat .chat-top-title { flex: 1; }
          .standalone-chat .chat-top-sub { color: var(--chat-sub); }
          .standalone-chat .chat-top-sub ha-icon { flex: 0 0 auto; color: var(--ca-green-text); }
          .standalone-chat .chat-list { background: color-mix(in srgb, var(--ca-text) 4%, var(--ca-bg)); }
          .standalone-chat .chat-top.compact .chat-back,
          .standalone-chat .chat-plus-menu button { color: var(--ca-text); }
          .standalone-chat .chat-field-btn:not(.rec) { color: var(--chat-sub); }
          .standalone-chat .chat-field input[type="text"] { color: var(--ca-text); }
          .standalone-chat .chat-field input[type="text"]::placeholder { color: var(--chat-sub); opacity: 1; }
          .standalone-chat .chat-field input:placeholder-shown { text-overflow: ellipsis; }
          .standalone-chat .chat-round.ghost { background: var(--chat-fill); color: var(--ca-text); }
          .standalone-chat .chat-top .chat-round {
            flex: 0 0 auto; width: 40px; padding: 0; border-radius: 50%; --mdc-icon-size: 20px;
          }
          .standalone-chat .chat-bubble.incoming {
            background: var(--ca-bg); box-shadow: 0 0 0 1px var(--chat-line);
          }
          .standalone-chat .chat-bubble.incoming .chat-sender { color: var(--chat-sub); opacity: 1; }
          .standalone-chat .chat-bubble.incoming .chat-quote { background: var(--chat-fill); }
          .standalone-chat .chat-quote b, .standalone-chat .chat-reply-text b { color: var(--ca-primary-text); }
          .standalone-chat .chat-bubble.outgoing .chat-quote b { color: inherit; }
          .standalone-chat .chat-field, .standalone-chat .chat-plus-menu {
            background: var(--chat-fill); border-color: var(--chat-line);
          }
          .standalone-chat .chat-field:focus-within { border-color: var(--primary-color, #3b82f6); }
          .standalone-chat .chat-plus-menu button:hover { background: var(--chat-fill); }
          .standalone-chat .chat-reply-bar { background: var(--chat-fill); color: var(--ca-text); }
          .standalone-chat .chat-pinned { background: var(--ca-bg); border-color: var(--chat-line); }
          .standalone-chat .chat-empty, .standalone-chat .chat-activity { color: var(--chat-sub); }
          .ca-note.subtle { background: transparent; border: 1px dashed var(--ca-border, var(--divider-color)); color: var(--ca-muted); font-size: 0.82rem; }
          .ca-note.subtle ha-icon { color: var(--ca-muted); }
          .ca-note.error { background: color-mix(in srgb, var(--ca-red) 14%, transparent); color: var(--ca-text); }
          .ca-note.error ha-icon { color: var(--ca-red); }
          /* Version notice between partners (v2.49.0) */
          .ca-ver-chip {
            display: inline-flex; align-items: center; gap: 2px;
            font-size: 0.65rem; font-weight: 600; line-height: 1;
            padding: 2px 5px; border-radius: var(--ca-r-sm);
            color: var(--ca-subtext); border: 1px solid color-mix(in srgb, var(--ca-muted) 40%, transparent);
            vertical-align: middle; cursor: help; white-space: nowrap;
          }
          .ca-ver-chip ha-icon { --mdc-icon-size: 12px; }
          .ca-ver-chip.warn { color: var(--ca-amber); border-color: color-mix(in srgb, var(--ca-amber) 50%, transparent); }
          .ca-ver-chip.critical { color: var(--ca-red); border-color: var(--ca-red); background: color-mix(in srgb, var(--ca-red) 12%, transparent); }
          .ca-row-sub.ca-ver-crit { color: var(--ca-red); }
          .ca-tx-item {
            padding: 10px 8px 10px 12px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            border-left: 3px solid var(--ca-primary);
          }
          .ca-tx-open {
            flex: 1;
            min-width: 0;
            min-height: 44px;
            padding: 0;
            color: inherit;
            font: inherit;
            text-align: start;
            border: 0;
            background: none;
            cursor: pointer;
          }
          .ca-tx-open:focus-visible { outline: none; box-shadow: var(--ca-focus); }
          .ca-tx-suggestions { margin: 6px 0 0 30px; min-height: 44px; }
          .ca-search.ca-tx-search { min-height: 44px; font-size: 1rem; }
          .ca-tx-status { font-size: 0.78rem; color: var(--ca-subtext); }
          .ca-tx-status:empty { display: none; }
          .ca-tx-hit { display: block; width: 100%; min-height: 44px; padding: 6px 4px 6px 30px; border: 0; border-radius: var(--ca-r-sm); background: none; color: var(--ca-subtext); font: inherit; font-size: 0.8rem; line-height: 1.4; text-align: start; cursor: pointer; }
          .ca-tx-hit span { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; }
          .ca-tx-hit:focus-visible { outline: none; box-shadow: var(--ca-focus); }
          .ca-tx-hit mark, .ca-tx-text mark { background: color-mix(in srgb, var(--ca-primary) 35%, transparent); color: inherit; border-radius: 3px; }
          .ca-tx-head { display: flex; align-items: center; gap: 10px; }
          .ca-tx-icon { color: var(--ca-primary-text, var(--ca-primary)); display: inline-flex; }
          .ca-tx-titles { flex: 1; min-width: 0; }
          .ca-tx-title { display: block; font-weight: 600; font-size: 0.9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ca-tx-meta { display: block; font-size: 0.72rem; color: var(--ca-subtext); margin-top: 1px; }
          .ca-tx-preview {
            margin: 6px 4px 0 30px;
            font-size: 0.78rem;
            line-height: 1.4;
            color: var(--ca-subtext);
            display: flex;
            flex-direction: column;
            gap: 2px;
          }
          .ca-tx-preview > div { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ca-tx-note { font-size: 0.75rem; color: var(--ca-subtext); white-space: pre-line; }
          .ca-tx-preview b { color: var(--ca-text); font-weight: 600; }
          .ca-tag { font-size: 0.66rem; font-weight: 700; padding: 1px 6px; border-radius: 6px; background: var(--ca-surface-3); color: var(--ca-subtext); vertical-align: middle; }
          .ca-search {
            width: 100%;
            box-sizing: border-box;
            min-height: 40px;
            padding: 0 14px;
            border-radius: var(--ca-r-full);
            border: 1px solid var(--ca-border);
            background: var(--ca-surface-1);
            color: var(--ca-text);
            font: inherit;
            font-size: 0.85rem;
          }
          .ca-search:focus { outline: none; box-shadow: var(--ca-focus); }
          .ca-subtabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 0 0 12px; }
          .ca-subtab { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; padding: 0 14px; border-radius: 999px; border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--ca-subtext); font: inherit; font-size: 0.85rem; font-weight: 600; cursor: pointer; --mdc-icon-size: 18px; }
          .ca-subtab:hover { color: var(--ca-text); }
          .ca-subtab.active { background: var(--ca-primary-fill, var(--ca-primary)); border-color: transparent; color: var(--text-primary-color, #fff); }
          .ca-subtab:focus-visible { outline: 2px solid var(--ca-primary); outline-offset: 2px; }
          @media (max-width: 480px) {
            .ca-subtabs { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -4px 12px; padding: 0 4px; }
            .ca-subtabs::-webkit-scrollbar { display: none; }
            .ca-subtab { flex-shrink: 0; }
          }
          /* No flex gap in here as in .ca-pane: same 18/8 px spacing by margin */
          .ca-set-panel > .ca-section-title { margin: 18px 2px 8px; }
          .ca-set-panel > .ca-section-title:first-child { margin-top: 0; }
          .ca-set-group { border-radius: var(--ca-r-md); background: var(--ca-surface-1); border: 1px solid var(--ca-border); overflow: hidden; }
          .ca-set-row { display: flex; align-items: center; gap: 12px; padding: 10px 12px; min-height: 44px; }
          .ca-set-row + .ca-set-row, #globalRingDialog + .ca-set-row { border-top: 1px solid var(--ca-border); }
          .ca-check-dot { display: inline-block; width: 8px; height: 8px; margin-left: 4px; border-radius: 50%; background: var(--warning-color, #ffa600); }
          .ca-set-row > ha-icon { color: var(--ca-subtext); --mdc-icon-size: 20px; flex-shrink: 0; }
          .ca-set-text { flex: 1; min-width: 0; font-size: 0.88rem; font-weight: 600; }
          .ca-set-text small { display: block; font-weight: 400; font-size: 0.74rem; color: var(--ca-subtext); margin-top: 1px; overflow-wrap: anywhere; }
          .ca-set-text small.mono { font-family: monospace; }
          #globalRingDialog:not([open]) { display: none; }
          #globalRingDialog::backdrop { background: rgba(0, 0, 0, 0.78); backdrop-filter: blur(8px); }
          #globalRingDialog { width: calc(100% - 32px); max-height: calc(100% - 32px); }
          #btnOpenGlobalRing, #globalRingDialog button { min-width: 44px; min-height: 44px; }
          .ca-reachability { border: 0; border-block: 1px solid var(--ca-border); padding: 0; margin: 0; min-inline-size: 0; }
          .ca-reachability-label { cursor: pointer; min-height: 48px; box-sizing: border-box; }
          .ca-reachability-label:has(input:disabled) { color: var(--ca-subtext); cursor: default; }
          .ca-reachability-label input { accent-color: var(--primary-color); margin: 0; width: 18px; height: 18px; flex-shrink: 0; }
          /* Statistics tab (v2.22.0) */
          .st-toolbar { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; margin-bottom: 12px; }
          .st-since { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px; margin-bottom: 12px; font-size: 0.8rem; color: var(--ca-subtext); }
          .st-since span { margin-right: auto; }
          .st-since .chip-btn { min-height: 44px; padding: 0 14px; font-size: 0.8rem; }
          .st-segs { display: inline-flex; background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: 999px; padding: 2px; }
          .st-seg { border: none; background: none; color: var(--ca-subtext); font: inherit; font-size: 0.8rem; font-weight: 600; padding: 6px 12px; min-height: 32px; border-radius: 999px; cursor: pointer; }
          .st-seg.on { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--text-primary-color, #fff); }
          .st-seg:focus-visible, .st-call:focus-visible { outline: 2px solid var(--ca-primary); outline-offset: 2px; }
          .st-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 4px; }
          .st-kpi { background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); padding: 10px 12px; min-width: 0; }
          .st-kpi ha-icon { --mdc-icon-size: 18px; color: var(--ca-primary-text, var(--ca-primary)); }
          .st-kpi-val { font-size: 1.25rem; font-weight: 700; margin-top: 2px; }
          .st-kpi-label { font-size: 0.74rem; color: var(--ca-subtext); }
          .st-delta { font-weight: 700; }
          .st-delta.up { color: var(--ca-green); }
          .st-delta.down { color: var(--ca-subtext); }
          .st-list { display: flex; flex-direction: column; gap: 6px; }
          .st-prow { display: flex; align-items: center; gap: 10px; padding: 8px 10px; background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); }
          .st-rank { width: 22px; text-align: center; font-weight: 700; color: var(--ca-subtext); flex-shrink: 0; }
          .st-pmain { flex: 1; min-width: 0; }
          .st-pname { font-weight: 600; font-size: 0.88rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .st-bar { height: 6px; border-radius: 3px; background: var(--ca-border); margin: 4px 0 3px; overflow: hidden; }
          .st-bar span { display: block; height: 100%; border-radius: 3px; background: var(--ca-primary); }
          .st-psub { font-size: 0.74rem; color: var(--ca-subtext); }
          .st-call { width: 40px; height: 40px; border-radius: 50%; border: none; background: color-mix(in srgb, var(--ca-green) 18%, transparent); color: var(--ca-green); cursor: pointer; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center; }
          .st-chart { display: flex; align-items: flex-end; gap: 3px; height: 120px; padding: 8px 4px 0; background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); }
          .st-col { flex: 1; min-width: 0; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; }
          .st-colbar { width: 100%; max-width: 22px; background: var(--ca-primary); border-radius: 3px 3px 0 0; }
          .st-collabel { font-size: 0.62rem; color: var(--ca-subtext); height: 16px; line-height: 16px; overflow: hidden; }
          .st-heat { display: grid; grid-template-columns: 24px repeat(24, minmax(0, 1fr)); gap: 2px; align-items: center; }
          .st-hlabel { font-size: 0.66rem; color: var(--ca-subtext); }
          .st-hcell { aspect-ratio: 1; border-radius: 2px; background: var(--ca-primary); }
          .st-hhour { font-size: 0.62rem; color: var(--ca-subtext); }
          .st-chips { display: flex; flex-wrap: wrap; gap: 6px; }
          .st-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 0.8rem; padding: 5px 10px; border-radius: 999px; background: var(--ca-surface-1); border: 1px solid var(--ca-border); }
          .st-chip ha-icon { --mdc-icon-size: 16px; color: var(--ca-subtext); }
          .st-foot { font-size: 0.72rem; color: var(--ca-subtext); text-align: center; margin-top: 14px; }
          .st-foot.st-left { text-align: left; margin-top: 0; }
          .st-gap { margin-top: 8px; }
          .st-rank ha-icon { --mdc-icon-size: 18px; }
          .history-badge.claimed { background: var(--ca-surface-1); color: var(--ca-subtext); }
        </style>

        <div class="card-box">
          <div class="header">
            <div class="logo-wrap">
              <img src="${CA_ICON_URL}" class="header-icon" alt="ChatAssistant" />
              <span class="ca-title-stack">
                <span id="cardTitle">${this._escape(this._config.title || 'ChatAssistant')}</span>
                <span class="ca-version" title="${caT('Aktive Version von ChatAssistant')}">v${CA_VERSION}</span>
              </span>
              ${this._xploraDotHtml()}
            </div>
            <div class="header-actions">
              <button id="btnCollapseTile" class="chip-btn header-icon-btn" ${this._layout === 'tile' && (this._isTileExpanded || (this._call && !this._tileCollapsedInCall)) ? '' : 'hidden'} title="${caT('Zur Kachelansicht minimieren')}" aria-label="${caT('Karte minimieren')}">
                <ha-icon icon="mdi:close"></ha-icon>
              </button>
              <button id="btnToggleDnd" class="chip-btn header-icon-btn ${this._isDnd ? 'dnd-active' : ''}" title="${this._isDnd ? caT('Nicht stören an') : caT('Nicht stören aus')}" aria-label="${this._isDnd ? caT('Nicht stören an') : caT('Nicht stören aus')}">
                ${this._isDnd ? '<ha-icon icon="mdi:bell-sleep"></ha-icon>' : '<ha-icon icon="mdi:bell-ring-outline"></ha-icon>'}
              </button>
              <button class="station-badge" id="stationBadge" title="${caT('Name dieses Geräts ändern: {0}', this._escape(this._stationName))}" aria-label="${caT('Name dieses Geräts: {0}, antippen zum Ändern', this._escape(this._stationName))}"><ha-icon class="ca-i" icon="mdi:map-marker-outline"></ha-icon></button>
            </div>
          </div>

          <div aria-live="polite">
            <div class="ca-xplora-banner" id="xploraBanner" hidden>
              <button type="button" class="ca-xplora-open" id="xploraBannerOpen">
                <ha-icon icon="mdi:watch-variant" aria-hidden="true"></ha-icon><span></span>
              </button>
              <button type="button" id="xploraBannerClose" aria-label="${caT('Schließen')}" title="${caT('Schließen')}">
                <ha-icon icon="mdi:close" aria-hidden="true"></ha-icon>
              </button>
            </div>
          </div>
          <div id="viewContainer"></div>
        </div>
      `;
      caUiStyle(this.shadowRoot);
      this.shadowRoot.getElementById('xploraBannerOpen').onclick = () => this._openXploraBanner();
      this.shadowRoot.getElementById('xploraBannerClose').onclick = () => {
        this._dismissXploraBanner();
        this.shadowRoot.querySelector('.ca-tab.active, #tileBtnExpand')?.focus();
      };
      this._rendered = true;
    } else {
      const titleEl = this.shadowRoot.getElementById('cardTitle');
      if (titleEl) titleEl.innerText = this._config.title || 'ChatAssistant';
      this._renderHeaderBadges();
    }

    this._updateView();
  }


