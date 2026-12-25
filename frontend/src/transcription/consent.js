import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';

// ==========================================
// 4. ConsentDialog Module
// ==========================================
export class ConsentDialog {
  static visitorReplies() {
    return [
      {
        icon: 'package-variant-closed', label: caT('Paket ablegen'),
        text: caT('Bitte legen Sie das Paket vor die Haustür. Danke!'),
      },
      {
        icon: 'timer-sand', label: caT('Komme gleich'),
        text: caT('Einen Moment bitte, ich komme gleich zur Tür!'),
      },
      {
        icon: 'cancel', label: caT('Später'),
        text: caT('Wir haben gerade keine Zeit, bitte versuchen Sie es später.'),
      },
    ];
  }

  static renderIncomingCall(callerName, callMode, isDoorbell = false) {
    const isVideo = callMode === 'video';
    return `
      <div class="call-modal" role="alertdialog" aria-labelledby="callModalTitle" aria-describedby="callModalCaller">
        <div class="pulse-ring ring-active" aria-hidden="true"><ha-icon icon="mdi:bell-ring"></ha-icon></div>
        <div class="call-modal-title" id="callModalTitle">
          ${caT('Eingehender {0}!', isVideo ? caT('Videoanruf') : caT('Sprachanruf'))}
        </div>
        <div class="call-modal-caller" id="callModalCaller">
          ${caT('von {0}', `<strong>${caEscape(callerName)}</strong>`)}
        </div>
        <div class="consent-buttons">
          ${isVideo ? `
            <button id="btnAcceptVideo" class="btn-success">
              <ha-icon icon="mdi:video"></ha-icon> ${caT('Mit Video annehmen')}
            </button>
          ` : ''}
          <button id="btnAcceptAudio" class="btn-audio">
            <ha-icon icon="mdi:microphone"></ha-icon> ${caT('Nur Audio annehmen')}
          </button>
          <button id="btnReject" class="btn-danger">
            <ha-icon icon="mdi:phone-hangup"></ha-icon> ${caT('Ablehnen')}
          </button>
        </div>

        ${isDoorbell ? `<div class="quick-replies-container">
          <div style="font-size: 0.75rem; color: var(--ca-subtext); margin-bottom: 6px;">
            ${caT('⚡ Schnellantwort an Besucher senden:')}
          </div>
          <div style="display: flex; gap: 6px; justify-content: center; flex-wrap: wrap;">
            ${ConsentDialog.visitorReplies().map(({ icon, label, text }) => `
              <button type="button" class="chip-btn" data-reply="${caEscape(text)}">
                <ha-icon icon="mdi:${icon}"></ha-icon> ${caEscape(label)}
              </button>`).join('')}
          </div>
        </div>` : ''}
      </div>
    `;
  }

  static renderCalling(peerName) {
    return `
      <div class="call-modal">
        <div class="pulse-ring"><ha-icon icon="mdi:phone-outgoing"></ha-icon></div>
        <div class="call-modal-title">
          ${caT('Anruf an {0} …', peerName)}
        </div>
        <div class="call-modal-caller">
          ${caT('Es klingelt – warte, bis jemand abnimmt.')}
        </div>
        <div style="margin-top: 20px;">
          <button id="btnCancelCall" class="btn-danger">
            <ha-icon icon="mdi:close"></ha-icon> ${caT('Abbrechen')}
          </button>
        </div>
      </div>
    `;
  }
}

// ==========================================
// 5. TranscriptionEngine Module
// ==========================================
// Live captions in calls. Two ways to recognise speech:
//  * 'ha'      – the card finds sentences in its own microphone stream (voice
//                activity detection) and streams each one as 16 kHz PCM to
//                the speech-to-text engine of Home Assistant (Cloud, Whisper …)
//  * 'browser' – the Web Speech API of Chrome/Edge/Safari
// Both stop listening while the microphone is muted.

