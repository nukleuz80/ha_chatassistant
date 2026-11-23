/**
 * Mutual Consent Dialog for ChatAssistant
 * Ensures incoming calls require explicit confirmation before camera/mic activate.
 */
export class ConsentDialog {
  static renderIncomingCall(callerName, callMode) {
    const isVideo = callMode === 'video';
    return `
      <div class="call-modal">
        <div class="pulse-ring ring-active">🔔</div>
        <div class="call-modal-title">
          Eingehender ${isVideo ? 'Videoanruf' : 'Sprachanruf'}!
        </div>
        <div class="call-modal-caller">
          von <strong>${callerName}</strong>
        </div>
        <div class="consent-buttons">
          ${isVideo ? `
            <button id="btnAcceptVideo" class="btn-success">
              📹 Mit Video annehmen
            </button>
          ` : ''}
          <button id="btnAcceptAudio" class="btn-audio">
            🎙️ Nur Audio annehmen
          </button>
          <button id="btnReject" class="btn-danger">
            🔴 Ablehnen
          </button>
        </div>
      </div>
    `;
  }

  static renderCalling(peerName) {
    return `
      <div class="call-modal">
        <div class="pulse-ring">📡</div>
        <div class="call-modal-title">
          Rufe an: ${peerName}...
        </div>
        <div class="call-modal-caller">
          Warte auf Bestätigung des Gesprächspartners...
        </div>
        <div style="margin-top: 20px;">
          <button id="btnCancelCall" class="btn-danger">
            ❌ Abbrechen
          </button>
        </div>
      </div>
    `;
  }
}
