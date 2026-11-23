/**
 * Chat & Media Overlay for ChatAssistant
 * Manages text chat history and camera snapshot photo transfer.
 */
export class ChatOverlay {
  constructor(onSendMessage) {
    this._onSendMessage = onSendMessage;
    this._messages = [];
  }

  addMessage(senderName, text, image, isMe) {
    this._messages.push({
      senderName,
      text,
      image,
      isMe,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    });
  }

  clear() {
    this._messages = [];
  }

  renderMessages(listElement) {
    if (!listElement) return;
    listElement.innerHTML = this._messages.map((m) => `
      <div class="chat-bubble ${m.isMe ? 'outgoing' : 'incoming'}">
        <div class="chat-sender">${this._escape(m.senderName)} • ${m.time}</div>
        ${m.text ? `<div class="chat-text">${this._escape(m.text)}</div>` : ''}
        ${m.image ? `<img class="chat-img" src="${m.image}" alt="Bild" />` : ''}
      </div>
    `).join('');
    listElement.scrollTop = listElement.scrollHeight;
  }

  captureSnapshot(videoElement) {
    if (!videoElement) return null;
    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth || 640;
    canvas.height = videoElement.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.85);
  }

  _escape(str) {
    const el = document.createElement('div');
    el.innerText = str;
    return el.innerHTML;
  }
}
