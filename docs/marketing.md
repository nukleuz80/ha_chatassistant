# ChatAssistant 1.0.0 – Community-Start am 01.01.2027

Jan veröffentlicht die Beiträge selbst und beantwortet die Kommentare. Die Entwürfe stehen in Abschnitt 5. Vor dem Kopieren die Texte unter `/local/chatassistant_marketing/index.html` mit dieser Fassung abgleichen.

## 1. Zeitplan

| Schritt | Termin | Voraussetzung |
| :--- | :--- | :--- |
| Stabile Version 1.0.0 | Freitag, 01.01.2027 | Sicherheitsprüfung abgeschlossen |
| HA Community Forum (EN) und simon42 (DE) | Samstag, 02.01. oder Sonntag, 03.01.2027 | 1.0.0 stabil verfügbar, README und Wiki aktuell |
| Reddit r/homeassistant (EN) | 3–5 Tage nach den Forenbeiträgen | Erste Rückmeldungen eingearbeitet, nur ein Beitrag (Regel 6) |
| awesome-home-assistant | frühestens ab 23.05.2027 | Repository sechs Monate alt, Hinweis bei weniger als zehn Sternen beachten |
| YouTube | offen | Video nur nach Rückfrage bei Jan |

### Regeln für die Beiträge

* Den KI-Hinweis ganz oben stehen lassen, bei Reddit auch im ersten Kommentar. Jan schreibt die Antworten selbst.
* Keine Codeblöcke, keine Markenvergleiche und keine Titel, die nur zu Reaktionen auffordern.
* Nur Bilder mit Beispieldaten verwenden. PNGs liegen in `images/` und `images/en/`. GIFs für simon42 müssen unter 1 MB bleiben und 640 px breit sein.

## 2. Kernbotschaft / Core message

### Deutsch

**Deine Türklingel spricht mit dem Besuch – das ganze Gespräch bleibt lokal.**

Mit einer lokalen Assist-Pipeline fragt die Klingel „Brauchen Sie eine Unterschrift?“ Der KI-Türassistent von ChatAssistant meldet bei einer Paketlieferung das Ergebnis auf Wunsch per Push. Der automatische Türdialog ist in 1.0.0 als Vorschau verfügbar. Dieselbe Home-Assistant-Karte macht eure Tablets zur Video-Gegensprechanlage und bringt fünf Messenger, das FRITZ!Box-Festnetz und die Xplora-Kinderuhr zusammen.

### English

**Your doorbell talks to the visitor – the whole conversation stays local.**

“Do you need a signature?” With a local Assist pipeline, ChatAssistant’s AI door assistant asks about the delivery and can send the result to your phone. The autonomous door assistant is available as a preview in 1.0.0. The same Home Assistant card turns your tablets into a video intercom and brings together five messengers, your FRITZ!Box landline and a child’s Xplora watch.

## 3. Was nur ChatAssistant kann / What only ChatAssistant can do

### Deutsch

1. **KI-Türassistent (Vorschau).** Die Klingel fragt, wer da ist, und stellt je nach Antwort eine Rückfrage. Auf Wunsch bekommst du das Ergebnis als Push-Nachricht aufs Handy. Die Tür öffnet der Assistent nie selbst.
2. **Privatsphäre für die Familie.** Der Türdialog und die Gegensprechanlage können komplett lokal ohne Cloud-Konto laufen. Bei WebRTC-Anrufen sind Bild und Ton Ende-zu-Ende verschlüsselt.
3. **Von Haus zu Haus.** Lade Freunde oder Verwandte mit eigenem Home Assistant per QR-Code ein. Sie können auch als Gäste an eurer Hauskonferenz teilnehmen.
4. **Ein Posteingang.** Telegram, WhatsApp, Signal, Matrix und Discord teilen sich eine Karte mit dem FRITZ!Box-Festnetz und der Xplora-Kinderuhr.
5. **Beide entscheiden mit.** Live-Untertitel und Gesprächsprotokolle gibt es nur, wenn beide Seiten zustimmen. Eine KI kann das Protokoll auf Wunsch zusammenfassen.

### English

1. **AI door assistant (preview).** Your doorbell asks who’s there, follows up based on the answer and can send the result to your phone as a push notification. It never unlocks the door.
2. **Privacy for families.** The door conversation and intercom can run entirely locally without a cloud account. Audio and video on WebRTC calls are end-to-end encrypted.
3. **House to house.** Invite friends or family who run their own Home Assistant by QR code. They can also join your house conference as guests.
4. **One inbox.** Telegram, WhatsApp, Signal, Matrix and Discord share one card with your FRITZ!Box landline and your child’s Xplora watch.
5. **Both sides decide.** Live captions and transcripts require consent from both sides. An optional AI summary can condense the transcript.

## 4. Voraussetzungen und Ausblick

### Was lokal bleibt

* **Türdialog.** Der autonome Modus braucht eine Eufy-Klingel mit Gegensprechen über `eufy-security-ws`, FFmpeg und eine Assist-Pipeline mit Spracherkennung und Sprachausgabe. Für lokale Verarbeitung beide Schritte lokal einrichten und Cloud-Ausweichdienste ausschalten. Der Ton wurde an der T8200 getestet. Der Alltagstest des Dialogs steht noch aus.
* **Anrufe.** Browser brauchen HTTPS für Mikrofon und Kamera. Die Ende-zu-Ende-Verschlüsselung betrifft Bild und Ton der WebRTC-Anrufe. Beim Verbindungsaufbau kann WebRTC standardmäßig Cloudflare STUN kontaktieren. „Lokal / eigener TURN“ schaltet öffentliche STUN-Server ab.
* **Externe Verbindungen.** Bei Freunden gehen Daten an den anderen Haushalt, bei anonymen Raum-Codes an den Vermittlungsdienst 0.peerjs.com. Messenger, Xplora, Push sowie Cloud-Dienste für Sprache oder KI erhalten bei Nutzung die jeweiligen Daten. WhatsApp und Signal benötigen lokale Zusatzdienste.

Details im Wiki zur [Einrichtung des Türassistenten](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomer-Türassistent) und zum [Datenschutz](https://github.com/nukleuz80/ha_chatassistant/wiki/Datenschutz-und-DSGVO).

### Geplant – nicht in 1.0.0 / Planned – not in 1.0.0

| Deutsch | English |
| :--- | :--- |
| Das Haus als Gesprächspartner im Familienchat | The house as a participant in the family chat |
| Nachrichten je nach Anwesenheit über den passenden Kanal zustellen | Route messages based on who’s home |
| Gesprächsgedächtnis für spätere Rückfragen | Conversation memory for follow-up questions |
| Sprachnachrichten vom Echo aus senden | Send voice messages from an Echo |
| Tageszusammenfassung für die Familie | A daily recap for the family |

## 5. Entwürfe je Zielort

### 5.1 HA Community Forum (EN) – Share your Projects / Custom Integrations

**Title** — ChatAssistant 1.0.0 brings a local AI door assistant to Home Assistant (preview)

> **AI disclosure** — I built ChatAssistant with substantial AI assistance and used AI to help write this post. I answer questions here myself.
>
> Hi everyone,
>
> “Do you need a signature?” That’s what my doorbell can ask after a visitor says they’re delivering a parcel. ChatAssistant’s AI door assistant listens for the reply and can send the result to my phone. It never unlocks the door.
>
> **The autonomous mode is a preview.** It needs an Eufy doorbell with two-way audio via eufy-security-ws, FFmpeg and an Assist pipeline. I’ve tested audio on the T8200. The full conversation still needs everyday testing. You can run speech recognition and speech output locally so the conversation stays at home.
>
> **What else is in the card?**
> * Call another room by voice or video, broadcast to every room or start a house conference for up to six people. Invite relatives with their own Home Assistant by QR code to join as guests.
> * Use Telegram, WhatsApp, Signal, Matrix, Discord, a FRITZ!Box landline and a child’s Xplora watch from one inbox.
> * Turn on live captions or transcripts if both sides agree. AI summaries are optional.
>
> **Privacy** — The intercom needs no cloud account. WebRTC audio and video are end-to-end encrypted. You can disable the default Cloudflare STUN lookup. Anonymous room codes use 0.peerjs.com. Push, messaging, Xplora and cloud speech or AI services share relevant data with their providers when used. WhatsApp and Signal need local add-ons.
>
> **Setup** — On Home Assistant 2026.11.0 or later, add the [repository](https://github.com/nukleuz80/ha_chatassistant) to the Marketplace as a custom integration, download it and restart Home Assistant. Add ChatAssistant and choose where to put the card. Your browser needs HTTPS for the microphone and camera.
>
> [Quick start](https://github.com/nukleuz80/ha_chatassistant/wiki) · [Door assistant setup](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomous-Door-Assistant) · [Privacy](https://github.com/nukleuz80/ha_chatassistant/wiki/Privacy-and-GDPR)
>
> ChatAssistant is MIT licensed and available in English and German. If you try the door assistant, I’d love to hear which doorbell and speech engines you used and how well they handled background noise.

Bilder aus dem Repository – `images/en/ha_start_friends.png`, `images/en/ha_messenger_telegram.png`, `images/en/ha_mobile_light.png`.

### 5.2 simon42 Community (DE) – Projekte / Integrationen

**Titel** — ChatAssistant 1.0.0 – Lokaler KI-Türassistent für Home Assistant als Vorschau

> **KI-Hinweis** — Ich habe ChatAssistant mit viel KI-Hilfe entwickelt und auch für diesen Beitrag KI genutzt. Eure Fragen beantworte ich selbst.
>
> Hallo zusammen,
>
> es klingelt, jemand bringt ein Paket. „Brauchen Sie eine Unterschrift?“ Diese Frage kann die Klingel stellen. Der KI-Türassistent von ChatAssistant fragt nach und kann das Ergebnis per Push aufs Handy schicken. Die Tür öffnet er nie selbst.
>
> **Der automatische Türdialog ist eine Vorschau.** Ihr braucht eine Eufy-Klingel mit Gegensprechfunktion über eufy-security-ws, FFmpeg und eine Assist-Pipeline. Den Ton habe ich an der T8200 getestet. Der Alltagstest des Gesprächs steht noch aus. Wenn ihr Spracherkennung und Sprachausgabe lokal einrichtet, bleibt das Gespräch im Haus.
>
> **Was die Karte im Familienalltag noch kann**
> * Vom Küchentablet im Kinderzimmer anrufen, alle Räume per Rundruf erreichen oder eine Hauskonferenz mit bis zu sechs Personen starten. Verwandte mit eigenem Home Assistant könnt ihr per QR-Code als Gäste einladen.
> * Telegram, WhatsApp, Signal, Matrix, Discord, FRITZ!Box-Festnetz und Xplora-Kinderuhr in einem Posteingang nutzen.
> * Live-Untertitel und Gesprächsprotokolle aktivieren, wenn beide Seiten zustimmen. Auf Wunsch fasst eine KI das Gespräch zusammen.
>
> **Datenschutz** — Die Gegensprechanlage läuft ohne Cloud-Konto. Bild und Ton der WebRTC-Anrufe sind Ende-zu-Ende verschlüsselt. Cloudflare STUN ist ab Werk aktiv und lässt sich abschalten. Anonyme Raum-Codes nutzen 0.peerjs.com. Bei Push, Messengern, Xplora und Cloud-Diensten für Sprache oder KI gehen die jeweiligen Daten an die Anbieter. WhatsApp und Signal brauchen lokale Zusatzdienste.
>
> **Einrichtung** — Ab Home Assistant 2026.11.0 könnt ihr das [Repository](https://github.com/nukleuz80/ha_chatassistant) im Marketplace als benutzerdefinierte Integration eintragen. Nach dem Download Home Assistant neu starten, ChatAssistant hinzufügen und einen Platz für die Karte wählen. Für Mikrofon und Kamera braucht der Browser HTTPS.
>
> [Schnellstart](https://github.com/nukleuz80/ha_chatassistant/wiki) · [Türassistent einrichten](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomer-Türassistent) · [Datenschutz](https://github.com/nukleuz80/ha_chatassistant/wiki/Datenschutz-und-DSGVO)
>
> ChatAssistant ist kostenlos (MIT) und auf Deutsch und Englisch verfügbar. Mich interessiert besonders, wie gut eure lokale Spracherkennung mit Straßengeräuschen klarkommt.

Bilder aus dem Repository – `images/ha_start_friends.png`, `images/ha_telefon.png`, `images/ha_mobile_light.png`.

### 5.3 Reddit r/homeassistant (EN) – Galerie, Flair „Personal Setup“ oder „Custom Integration“

**Title** — I built a local AI door assistant that asks delivery drivers if they need a signature (preview in ChatAssistant 1.0.0)

**Galerie** — `images/en/ha_start_friends.png`, `images/en/ha_messenger_telegram.png`, `images/en/ha_telefon.png`, `images/en/ha_mobile_light.png`

**Erste Bildunterschrift und erste Zeile des direkt folgenden Kommentars** – den KI-Hinweis an beiden Stellen verwenden.

> **AI disclosure** — This is my own project. AI helped me build it and write this post. I’ll answer comments myself.
>
> When someone rings, ChatAssistant asks who’s there. If it’s a delivery, the doorbell can ask about a signature and send the result to my phone. It never unlocks the door. Speech recognition and speech output can both run locally.
>
> The AI door assistant is a preview in 1.0.0. It needs an Eufy doorbell with talkback via eufy-security-ws, FFmpeg and an Assist pipeline. Audio was tested on the T8200. Everyday testing of the conversation is still ahead.
>
> The screenshots show the rest of the card. It’s a family intercom with QR invites for other Home Assistant households to join a conference, plus one inbox for five messengers, a FRITZ!Box landline and an Xplora watch. Captions and transcripts need both sides’ consent. AI summaries are optional.
>
> WebRTC calls use end-to-end encrypted audio and video without a cloud account. Browser mic and camera need HTTPS. Default Cloudflare STUN can be disabled. Anonymous room codes use 0.peerjs.com. Push, messengers, Xplora and cloud speech or AI services send data to their providers when used. WhatsApp and Signal need local add-ons.
>
> [GitHub](https://github.com/nukleuz80/ha_chatassistant) · [Door assistant setup](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomous-Door-Assistant) · [Privacy](https://github.com/nukleuz80/ha_chatassistant/wiki/Privacy-and-GDPR)

### 5.4 YouTube

Noch kein Video. Nach Jans Freigabe mit Beispieldaten zeigen, wie die Klingel nach einer Unterschrift fragt und die Meldung auf dem Handy erscheint. Danach einen Anruf vom Küchentablet ins Kinderzimmer zeigen.

## 6. Vor dem Posten erledigen – 1.0.0

* [ ] Sicherheitsprüfung abgeschlossen und 1.0.0 als stabile Version veröffentlicht.
* [ ] README, Wiki und Kopierseite mit 1.0.0 abgeglichen. Voraussetzungen und Vorschauhinweis zum Türdialog geprüft.
* [ ] Schnellstart für 1.0.0 auf einem frischen Test-HA durchgespielt.
* [x] GitHub-Beschreibung nennt Discord und FRITZ!Box, Topics ergänzt.
* [ ] Social-Preview-Bild über die GitHub-Weboberfläche gesetzt.
* [x] Forenbilder auf höchstens 1 MB geprüft.
* [ ] KI-Hinweis steht in jedem Beitrag oben. Bilder enthalten nur Beispieldaten. Geplante Funktionen erscheinen nur im Ausblick.
