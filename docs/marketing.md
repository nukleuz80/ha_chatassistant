# Marketing-Paket ChatAssistant (D18)

Community-Start mit Version 1.0.0 am 01.01.2027. Jan postet selbst, Claude bereitet Texte und Bilder vor.
Kopierseite mit allen Texten: `/local/chatassistant_marketing/index.html` im echten HA.

## 1. Zeitplan

| Schritt | Wann | Bedingung |
| :--- | :--- | :--- |
| Version 1.0.0 stabil freigeben | 01.01.2027 | eine Woche ohne P1/P2-Befund (D17) |
| HA Community Forum (EN) + simon42 (DE) | Mo 11.01.2027 mit Zug 3 (stabil) | stabiles Release, README/Wiki aktuell |
| Reddit r/homeassistant (EN) | 3–5 Tage nach dem Forum | erste Rückmeldungen eingearbeitet; nur **ein** Post (Regel 6) |
| YouTube | offen | **Video nur nach Rückfrage bei Jan** |
| awesome-home-assistant | frühestens **23.05.2027** | Repo muss 6 Monate alt sein (angelegt 23.11.2026); Hinweis bei < 10 Sternen |

Regeln aus der Brainstorm-Erfahrung:

* **KI-Hinweis** gleich oben im ersten Beitrag (Pflicht im HA-Forum, auf Reddit und bei simon42 fair). Antworten auf Kommentare schreibt Jan selbst (Forum und Reddit verbieten KI-Antworten).
* Keine Codeblöcke in Forenbeiträge kopieren (die Zäune landen mit im Text).
* Bilder: PNG aus `images/` bzw. `images/en/`, alle mit Beispieldaten. GIFs unter 1 MB und mit 640 px Breite, sonst macht simon42 ein JPEG daraus.
* Kein Engagement-Bait in Titeln, keine Vergleiche mit Markennamen.

## 2. Kernbotschaft

**Ein Satz (DE):** Gegensprechanlage, Türklingel, fünf Messenger und FRITZ!Box-Festnetz in einer Home-Assistant-Karte, lokal und Ende-zu-Ende verschlüsselt.

**One line (EN):** Intercom, doorbell, five messengers and your FRITZ!Box landline in one Home Assistant card, local and end-to-end encrypted.

**Drei Gründe:** Alles in einer Karte · Lokal statt Cloud · In Minuten eingerichtet.

### Kurztext DE (ca. 60 Wörter)

ChatAssistant macht aus Wandtablets, Handys und PCs mit Home Assistant eine private Video-Gegensprechanlage. Du rufst das Kinderzimmer vom Küchentablet an, sprichst mit allen Räumen gleichzeitig, siehst beim Klingeln das Türbild auf jedem Gerät und beantwortest Telegram, WhatsApp, Signal, Matrix oder Discord am Dashboard. Mit FRITZ!Box auch das Festnetz. Ohne Cloud-Konto, ohne Medienserver, Bild und Ton Ende-zu-Ende verschlüsselt.

### Short text EN (about 60 words)

ChatAssistant turns the wall tablets, phones and PCs in your Home Assistant into a private video intercom. Call the kids' room from the kitchen tablet, talk to every room at once, see the doorbell camera on every device and answer Telegram, WhatsApp, Signal, Matrix or Discord right on your dashboard. With a FRITZ!Box, your landline too. No cloud account, no media server, audio and video end-to-end encrypted.

## 3. Feature-Liste

| DE | EN |
| :--- | :--- |
| Video- und Sprachanrufe zwischen allen Dashboards, Rundruf, Hauskonferenz bis 6 Teilnehmer | Video and voice calls between all dashboards, broadcast, house conference with up to 6 participants |
| Türklingel: Livebild auf jedem Gerät, Tür öffnen per 🔓, Besucherfoto | Doorbell: live view on every device, open the door with 🔓, visitor snapshot |
| Freunde mit eigenem Home Assistant per Einladungscode oder QR-Code, auch als Konferenz-Gäste | Friends with their own Home Assistant via invite code or QR code, also as conference guests |
| Anonymer Raum-Code für Gäste ohne Home Assistant | Anonymous room code for guests without Home Assistant |
| Telegram, WhatsApp, Signal, Matrix und Discord mit eigenem Reiter: Sprachnachrichten, Antworten, Galerie, Suche, geplante Nachrichten | Telegram, WhatsApp, Signal, Matrix and Discord in their own tabs: voice messages, replies, gallery, search, scheduled messages |
| FRITZ!Box-Festnetz mit Wählfeld, Telefonbuch und Klingeltönen | FRITZ!Box landline with dial pad, phone book and ringtones |
| Live-Untertitel und Gesprächsprotokolle, nur mit Zustimmung beider Seiten; KI-Zusammenfassung optional | Live captions and call transcripts, only with consent from both sides; optional AI summary |
| Anrufbuch und Statistik für den ganzen Haushalt, Push aufs Handy mit Antwort-Knöpfen, Ansagen auf Echo | Household call log and statistics, phone push with reply buttons, announcements on Echo |
| Installation über den Marketplace, die Einrichtung legt die Karte selbst an | Install from the Marketplace, setup places the card for you |
| Deutsch und Englisch, helles und dunkles Design, Handy und Tablet | German and English, light and dark theme, phone and tablet |

## 4. Lokal statt Cloud

Bewusst ohne Markennamen: „typische Cloud-Lösung“ meint Gegensprechfunktionen von Smart-Displays, Türklingel-Apps und Video-Messenger.

| | ChatAssistant | Typische Cloud-Lösung |
| :--- | :--- | :--- |
| Konto | keins, nur dein Home Assistant | Herstellerkonto pro Person |
| Bild und Ton im Haus | direkt von Gerät zu Gerät im Heimnetz | über Server des Anbieters |
| Verschlüsselung | Ende-zu-Ende (DTLS-SRTP), auch zu Freunden | je nach Anbieter, oft nur bis zum Server |
| Wenn das Internet ausfällt | Anrufe im Haus gehen weiter | meist kein Anruf möglich |
| Geräte | jeder Browser und die HA-App: Tablet, Handy, PC | Geräte und Apps des Herstellers |
| Automationen | Ereignisse und Dienste in Home Assistant (Klingel, Rundruf, Ansagen) | wenige oder keine |
| Kosten | kostenlos, MIT-Lizenz | teils Abo für Aufzeichnung und Funktionen |
| Was nach außen geht | ab Werk nur STUN für Anrufe übers Internet, alles andere einzeln zuschaltbar und in den Optionen erklärt | nicht einsehbar |

Ehrlich dazusagen (gehört in jeden Post oder in die erste Antwort):

* Mikrofon und Kamera brauchen im Browser HTTPS (z. B. Nabu Casa oder eigenes Zertifikat); ohne HTTPS nur zuhören.
* Anrufe übers Internet nutzen ab Werk STUN bei Cloudflare (abschaltbar); der Raum-Code nutzt 0.peerjs.com zur Vermittlung.
* Messenger-Module schicken Nachrichten natürlich an den jeweiligen Dienst, WhatsApp und Signal brauchen ein lokales Add-on.
* Mit viel KI-Hilfe gebaut.

## 5. Entwürfe je Zielort

### 5.1 HA Community Forum (EN), Kategorie „Share your Projects“ bzw. „Custom Integrations“

**Titel:** ChatAssistant: local intercom, doorbell, messengers and FRITZ!Box landline in one card

> **Disclosure:** I built this with heavy AI assistance (Claude). I review, test and use every change in my own home, and I answer questions here myself.
>
> Hi everyone,
>
> I wanted a family intercom for our wall tablets that does not need a cloud account, and it grew into ChatAssistant: a custom integration that ships its own card.
>
> **What it does**
> * Video and voice calls between any dashboards, phones and PCs, broadcast to all rooms and a house conference with up to 6 participants
> * Doorbell: live view on every device, open the door from the call
> * Telegram, WhatsApp, Signal, Matrix and Discord in their own tabs, with voice messages, replies and search
> * FRITZ!Box landline with dial pad and phone book
> * Friends with their own Home Assistant via invite code; an anonymous room code for everyone else
> * Live captions and transcripts, only if both sides agree; AI summary optional
>
> **Local first:** audio and video go straight between your devices, end-to-end encrypted, no media server. Out of the box only STUN leaves the house (for calls over the internet, can be turned off). Every option that sends something out says so in the settings.
>
> **Install:** Marketplace (custom repository for now), add the integration, the setup asks where to place the card. Mic and camera need HTTPS.
>
> GitHub: https://github.com/nukleuz80/ha_chatassistant
> Wiki with quick start: https://github.com/nukleuz80/ha_chatassistant/wiki
>
> It is MIT licensed, German and English. Feedback and bug reports are very welcome, especially from other browsers and tablets.

Bilder: `images/en/ha_start_friends.png`, `images/en/ha_messenger_telegram.png`, `images/en/ha_mobile_light.png`.

### 5.2 simon42 Community (DE), neuer Thread unter „Projekte / Integrationen“

**Titel:** ChatAssistant: lokale Gegensprechanlage mit Türklingel, Messengern und FRITZ!Box-Festnetz

> **Hinweis vorab:** Entstanden mit viel KI-Hilfe (Claude). Jede Änderung prüfe und nutze ich bei uns zu Hause, Fragen beantworte ich hier selbst.
>
> Hallo zusammen,
>
> bei uns hängen mehrere Tablets an der Wand, und ich wollte von Raum zu Raum sprechen, ohne durchs Haus zu rufen und ohne Cloud-Konto. Daraus ist ChatAssistant geworden, eine Integration, die ihre Karte gleich mitbringt.
>
> **Was sie kann**
> * Video- und Sprachanrufe zwischen allen Dashboards, Handys und PCs, Rundruf und Hauskonferenz mit bis zu 6 Teilnehmern
> * Türklingel: Livebild auf jedem Gerät, Tür direkt aus dem Anruf öffnen
> * Telegram, WhatsApp, Signal, Matrix und Discord in eigenen Reitern, mit Sprachnachrichten, Antworten und Suche
> * FRITZ!Box-Festnetz mit Wählfeld, Telefonbuch und Klingeltönen
> * Freunde mit eigenem Home Assistant per Einladungscode, für alle anderen ein anonymer Raum-Code
> * Live-Untertitel und Gesprächsprotokolle, nur wenn beide zustimmen; KI-Zusammenfassung optional
>
> **Lokal:** Bild und Ton laufen direkt zwischen euren Geräten, Ende-zu-Ende verschlüsselt, ohne Medienserver. Ab Werk geht nur STUN nach außen (für Anrufe übers Internet, abschaltbar). Jede Option, die etwas nach außen schickt, sagt das in den Einstellungen.
>
> **Installation:** über den Marketplace (vorerst als benutzerdefiniertes Repository), Integration hinzufügen, die Einrichtung fragt, wo die Karte hin soll. Für Mikrofon und Kamera braucht der Browser HTTPS.
>
> GitHub: https://github.com/nukleuz80/ha_chatassistant
> Wiki mit Schnellstart: https://github.com/nukleuz80/ha_chatassistant/wiki
>
> Kostenlos (MIT), Deutsch und Englisch. Ich freue mich über Rückmeldungen, gerade von anderen Tablets und Browsern.

Bilder: `images/ha_start_friends.png`, `images/ha_telefon.png`, `images/ha_mobile_light.png`.

### 5.3 Reddit r/homeassistant (EN), Bild-Post (Galerie), Flair „Personal Setup“ oder „Custom Integration“

**Titel:** I built a local intercom for my wall tablets: calls between rooms, doorbell, messengers and landline in one card

**Galerie:** `images/en/ha_start_friends.png`, `images/en/ha_messenger_telegram.png`, `images/en/ha_telefon.png`, `images/en/ha_mobile_light.png`

**Erster Kommentar (Jan postet ihn direkt nach dem Post):**

> Some details, since it is my own project: ChatAssistant is a custom integration that ships its own card. Calls between dashboards, phones and PCs go device to device, end-to-end encrypted, no cloud account and no media server. It also has a house conference (up to 6), doorbell live view with door opener, Telegram/WhatsApp/Signal/Matrix/Discord tabs, FRITZ!Box landline, and friends with their own HA via invite code.
>
> Out of the box only STUN leaves the house, everything else is opt-in and explained in the settings. Mic and camera need HTTPS.
>
> Built with a lot of AI assistance; I test everything in my own home.
>
> GitHub: https://github.com/nukleuz80/ha_chatassistant (MIT, German and English)

### 5.4 YouTube

Noch kein Video. Vorschlag für später (nur nach Jans OK): 60–90 s „Ein Abend mit ChatAssistant“ mit Beispieldaten: Klingel → Türbild auf dem Tablet → Rundruf „Essen ist fertig“ → Telegram-Antwort am Dashboard → Festnetzanruf. Danach Link in README, Wiki und Forenthreads nachtragen.

## 6. Vor dem Posten erledigen

* [ ] Version 1.0.0 stabil freigegeben (Jan)
* [x] GitHub-Beschreibung nennt Discord und FRITZ!Box, Topics ergänzt (07.12.: whatsapp, signal, discord, fritzbox, doorbell, video-call)
* [ ] Social-Preview-Bild im Repo gesetzt (Jan, nur über die GitHub-Weboberfläche)
* [ ] Schnellstart im Wiki einmal auf einem frischen Test-HA nachgespielt
* [x] Bilder für die Foren auf ≤ 1 MB geprüft (alle ca. 100 KB)
