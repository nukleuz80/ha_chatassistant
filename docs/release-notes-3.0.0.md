# ChatAssistant 3.0.0 · Entwurf / Draft

[Deutsch](#deutsch) · [English](#english)

## Deutsch

Mit 3.0.0 startet ChatAssistant in der Community. Hier sind die wichtigsten Änderungen seit 2.75.1, zusammengefasst aus dem [Änderungsprotokoll](../CHANGELOG_de.md) bis einschließlich 3.0.0-beta.1.

### Vor dem Update

Falls deine Automationen prüfen, ob die Telefon-App erreichbar ist, ersetze für diesen Fehler den Code `unreachable` durch `ami_unreachable`. Die neuen Ereignisse `ami_unreachable` und `ami_recovered` melden Ausfall und Wiederkehr.

### Stationen und Anrufe

- Der erste Reiter heißt jetzt **Chat**.
- Bei mehreren offenen Tabs klingelt nur einer pro Gerät. Du kannst den Anruf in jedem Tab annehmen oder ablehnen. Der Titel eines Hintergrund-Tabs blinkt bei Anrufen.
- **Telefon** zählt verpasste Festnetzanrufe der letzten sieben Tage, **Protokolle** nur neue Einträge. Öffnest du den jeweiligen Reiter, verschwindet die Zahl auf allen Geräten deines HA-Profils.

### 🧪 Experimentell

Diese Funktionen liefen in Tests, sind aber auf echten Geräten noch nicht breit erprobt.

- **Passive Stationen.** Unter **Erreichbarkeit auf allen HA-Seiten** kannst du Geräte schon beim Öffnen von Home Assistant als Station anzeigen lassen. Das aktiviert weder Anrufe noch das Mikrofon. Damit es auch auf Seiten ohne Karte klingelt, schalte **Auf allen HA-Seiten** am jeweiligen Gerät ein. Browser-Benachrichtigungen und Vorschauen für **Neue Nachrichten** auf Seiten ohne Karte sind optional.
- Unter **Bildschirmfreigabe** legst du getrennt für Hausanrufe und externe Gespräche fest, ob Teilen erlaubt ist. Wähle, wer teilen darf und ob Schärfe oder flüssige Bewegung wichtiger ist. Teilen geht nur über HTTPS im Desktop-Browser (Chrome, Edge, Firefox oder Safari), auch mit Freunden. Ton ist nur in Chrome am PC möglich und ab Werk aus. In der HA-App für iOS und Android sowie im Handy-Browser kannst du nur zuschauen. Die HA-App am Mac ist ungetestet.
- Unter **Ansagen & Namen → Lautstärke nach Uhrzeit** kannst du Echo-Ansagen abends leiser stellen. Der vorgeschlagene Zeitplan beginnt tagsüber bei Stufe 6 und senkt ab 18 Uhr stündlich um eine Stufe bis auf 3. Nach jeder Ansage stellt ChatAssistant die vorherige Gerätelautstärke wieder her. Die Option ist ab Werk aus. Unter **Ausnahmen** können einzelne Ansagearten abends die Tageslautstärke behalten. Die Ruhezeit gilt weiterhin.
- Auch die Messenger-Module **Matrix** und **Discord** sind experimentell.

**Fernsteuerung (G7)** ist ein experimentelles Konzept und in 3.0.0 nicht enthalten.

### Messenger und Xplora

- Durchsuche alle Chats, verwalte Gruppen in der Chat-Info und lösche mehrere Nachrichten auf einmal oder leite sie gemeinsam weiter. Je nach Dienst kannst du Kontakte, Sticker und GIFs teilen, Umfragen starten und Nachrichten automatisch löschen lassen oder zur einmaligen Ansicht senden.
- Bei Signal kannst du für einen neuen Chat alle Kontakte des gekoppelten Handys durchsuchen. Im Chat siehst du das Profilbild des Kontakts.
- Xplora zeigt ungelesene Nachrichten pro Uhr sofort an. Ein Tipp auf das Banner öffnet den passenden Chat. Kurztexte verschickst du neben dem Eingabefeld, ohne deinen Entwurf zu verlieren. Die Uhr kann Sprachnachrichten aus der Karte jetzt abspielen.
- Du erkennst leichter, ob eine Uhr offline ist, lädt oder einen alten Akkustand meldet. Push mit Antwortfunktion und Echo-Ansagen für Xplora-Texte sind einzeln zuschaltbar, ab Werk aus und beachten die Ruhezeit.

### Zuverlässigere Bedienung

- Mehrere Karten teilen sich die Telefonanmeldung. Bei längerem Ausfall der Telefon-App erscheint ein Reparaturhinweis. Abgelaufene Zugänge führen zur erneuten Anmeldung. Für FRITZ!Box und CardDAV gelten zusammen höchstens 5.000 Kontakte.
- Die Türöffner-Bestätigung liegt wieder über dem Klingelfenster. Standbilder sind als solche gekennzeichnet und hängende Eufy-Streams starten erneut. Lange Dialoge lassen sich auf dem Handy scrollen und der Mikrofonpegel reagiert auch auf dem iPhone.

## English

ChatAssistant 3.0.0 is the first community release. These highlights cover changes since 2.75.1 through 3.0.0-beta.1 in the [changelog](../CHANGELOG.md).

### Before updating

If your automations check for an unreachable Phone app, replace the error code `unreachable` with `ami_unreachable` for that check. The new `ami_unreachable` and `ami_recovered` events report when the app goes offline and comes back.

### Stations and calls

- The first tab is now **Chat**.
- With several tabs open, only one rings per device. You can answer or decline in any tab. A background tab flashes its title for incoming calls.
- **Phone** counts missed landline calls from the past seven days. **Transcripts** counts only new entries. Opening either tab clears its count across all devices using your HA profile.

### 🧪 Experimental

These features worked in tests but have yet to be tried on a wide range of real devices.

- **Passive stations.** Under **Reachability on all HA pages**, you can show devices as stations as soon as Home Assistant opens. This alone does not enable calls or access the microphone. To receive calls on pages without the card, enable **On all HA pages** on each device that should ring. Browser notifications and **New messages** previews on pages without the card are optional.
- Under **Screen sharing**, allow sharing separately for house calls and external calls. Choose who can share and whether to prioritize detail or smooth motion. Sharing, including with friends, requires desktop Chrome, Edge, Firefox or Safari over HTTPS. Audio sharing is only available in Chrome on a PC and is off by default. The HA app on iOS and Android and mobile browsers are view-only. The HA app on Mac is untested.
- Under **Announcements & names → Schedule announcement volume**, you can make Echo announcements quieter in the evening. The suggested schedule starts at level 6 during the day and drops one level every hour from 6 pm to a minimum of 3. ChatAssistant restores the previous volume after each announcement. Scheduling is off by default. Under **Exceptions**, selected announcements can keep their daytime volume in the evening. Quiet hours still apply.
- The **Matrix** and **Discord** messenger modules are also experimental.

**Remote control (G7)** is an experimental concept and is not included in 3.0.0.

### Messengers and Xplora

- Search across chats, manage groups in chat info and delete or forward several messages at once. Depending on the service, you can share contacts, stickers and GIFs, run polls and send disappearing or view-once messages.
- In Signal, search all contacts on your linked phone when starting a chat. Chats now show the contact’s profile picture.
- Xplora shows unread counts per watch as messages arrive. Tap the banner to open the right chat. Send quick replies next to the message field without losing your draft. Watches can now play voice messages recorded in the card.
- It’s easier to tell when a watch is offline, charging or reporting an old battery level. Push notifications with replies and Echo announcements for Xplora texts are separate options. Both default to off and respect quiet hours.

### Reliability

- Multiple cards share a phone registration. Home Assistant shows a repair notice for extended Phone app outages and prompts you to sign in again when credentials expire. The 5,000-contact limit applies to FRITZ!Box and CardDAV combined.
- The door release confirmation appears above the doorbell pop-up again. Still images are clearly labelled and stalled Eufy streams restart. Long dialogs scroll on mobile and the microphone level meter now works on iPhone.
