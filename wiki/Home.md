# ChatAssistant Wiki

ChatAssistant ist eine Video- und Sprach-Gegensprechanlage, Türklingelzentrale und Messenger für Home Assistant. Im Dashboard kannst du anrufen und chatten, sehen, wer vor der Tür steht, und Festnetz, Messenger-Konten oder eine Xplora-Uhr einbinden.

ChatAssistant is a video and voice intercom, doorbell console and messenger for Home Assistant. Call or chat from your dashboard, see who is at the door, and connect your landline, messenger accounts or an Xplora watch.

**Funktionswünsche sind ausdrücklich willkommen!** Fehlt dir etwas in ChatAssistant? [Eröffne ein neues Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) und erzähl uns, was dir helfen würde.

**🧪 Experimentell** · Diese Funktionen liefen in Tests, sind aber auf echten Geräten noch nicht breit erprobt. Dazu gehören die Bildschirmfreigabe mit und ohne Ton (auch mit Freunden), die Echo-Lautstärke nach Uhrzeit samt Ausnahmen, passive Stationen und die Erreichbarkeit auf allen HA-Seiten sowie das Discord-Modul.

**Wie läuft es bei dir?** [Berichte in einem neuen Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new), was klappt und wo es hakt. Nenne bitte dein Gerät und den Browser oder die App. Besonders helfen uns Erfahrungen mit experimentellen Funktionen.

**Feature requests are welcome!** Is there something you’d like ChatAssistant to do? [Open a new issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) and tell us what would help.

**🧪 Experimental** · These features worked in tests but have yet to be tried on a wide range of real devices. This includes screen sharing with or without audio (also with friends), scheduled Echo volume and its exceptions, passive stations and reachability on all HA pages, and the Discord module.

**How did it work for you?** [Open a new issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) to tell us what worked and what went wrong. Include your device and browser or app. Reports on experimental features are especially helpful.

| 🇩🇪 Deutsch | 🇬🇧 English |
| :--- | :--- |
| **Einstieg** | **Getting started** |
| 🚀 [Schnellstart in 5 Minuten](Schnellstart) | 🚀 [Quick Start in 5 minutes](Quick-Start) |
| 📦 [Installation & Einrichtung](Installation-und-Einrichtung) | 📦 [Installation & Setup](Installation-and-Setup) |
| 🔍 [Warum ich dich einlade, ChatAssistant zu prüfen](https://github.com/nukleuz80/ha_chatassistant/blob/main/README_de.md#warum-es-chatassistant-gibt--und-warum-du-es-prüfen-sollst) | 🔍 [Why I invite you to test ChatAssistant](https://github.com/nukleuz80/ha_chatassistant/blob/main/README.md#why-chatassistant-exists--and-why-you-should-test-it) |

| 🇩🇪 Funktionen auf einen Blick | 🇬🇧 Features at a glance |
| :--- | :--- |
| **[Gegensprechanlage & Direktchat](Lokale-Gegensprechanlage-und-Hauskonferenz)**. Sprach- und Videoanrufe, Rundruf, Hauskonferenzen mit Gästen und Tonsteuerung pro Teilnehmer. Verschlüsselter Direktchat mit Text, Medien, Sprachnachrichten, Reaktionen, Antworten, Anheften, Bearbeiten, Löschen, Weiterleiten und Merken in Brainstorm oder Aufgabenlisten. | **[Intercom & direct chat](Local-Intercom-and-House-Conference)**. Voice and video calls, ring all, house conferences with guest invites and participant audio controls. Encrypted direct chat with text, media, voice messages, reactions, replies, pinning, editing, deletion, forwarding, and saving to Brainstorm or to-do lists. |
| **[Dashboard & Anrufsteuerung](Dashboard-Karten-und-Bedienung)**. Seitenleiste oder Dashboard-Karte als Kachel, Detailansicht oder Kiosk, schwebendes Anruffenster, 🧪 Bildschirmfreigabe im Desktop-Browser, Ton- und Kamerasteuerung, Live-Gesichtseffekte und eigene Klingeltöne. | **[Dashboard & call controls](Dashboard-Card-and-Usage)**. Sidebar or dashboard card with tile, detail and kiosk layouts, floating call dock, 🧪 screen sharing from a desktop browser, audio and camera controls, live face effects and custom ringtones. |
| **[Autonomer Türassistent](Autonomer-Türassistent)**. Eufy einrichten, Fragen anpassen und Paketablage testen. | **[Autonomous door assistant](Autonomous-Door-Assistant)**. Set up Eufy, edit questions and test parcel handling. |
| **[Türklingel & Kameras](Türklingel)**. Livebilder und Kamera-Reiter, Einblendung beim Klingeln, Besucherfotos, optionaler KI-Türassistent, Türöffner, Schnellantworten und Handy-Benachrichtigungen. | **[Doorbell & cameras](Doorbell)**. Live views and camera tabs, ring overlays, visitor snapshots, optional AI door assistant, door opener, quick replies and mobile notifications. |
| **[Freunde & Raum-Codes](Freunde-und-Remote-Verbindungen)**. Anrufe und Chats zwischen Home-Assistant-Installationen, PIN-geschützte Freundeseinladungen, Raum-Codes mit QR-Einladung und optionaler TURN-Relay. | **[Friends & room codes](Friends-and-Remote-Connections)**. Calls and chat between Home Assistant installations, PIN-protected friend invites, room codes with QR invitations, and optional TURN relay. |
| **[Festnetz & SIP](Festnetz-ueber-die-FRITZBox)**. Ein- und ausgehende Anrufe über FRITZ!Box oder einen SIP-Anbieter, Telefonbuchabgleich per FRITZ!Box oder CardDAV, Kontaktauswahl in unterstützten Handy-Browsern, Leitungswahl, Halten und Weitervermitteln. | **[Landline & SIP](Landline-via-FRITZBox)**. Incoming and outgoing calls via FRITZ!Box or a SIP provider, FRITZ!Box or CardDAV phone book sync, mobile contact picker in supported browsers, line selection, hold and transfer. |
| **[Assist-Nebenstelle `*44`](Assist-Nebenstelle)**. Tonverbindung prüfen, dem lokalen Sprachassistenten eine Frage stellen und den Sonnenstand per Telefontaste abfragen. | **[Assist extension `*44`](Assist-Extension)**. Check the audio connection, ask the local voice assistant a question and use the keypad to check the sun’s position. |
| **[Messenger-Konten](Messenger-Module)**. Telegram, WhatsApp (WAHA), Signal, 🧪 Discord und Matrix. Telegram-Alben, Linkvorschauen, Sprachnachrichten, Archivsuche mit Verlauf, Mediengalerie, optionales lokales Archiv, WhatsApp-Verlaufsimport, geplante Nachrichten und Vorlesen. | **[Messenger accounts](Messenger-Modules)**. Telegram, WhatsApp (WAHA), Signal, 🧪 Discord and Matrix. Telegram albums, link previews, voice messages, archive search with context, media gallery, optional local archive, WhatsApp history import, scheduled messages and read-aloud. |
| **[Messenger-Unterhaltungen](Messenger-Module)**. Antworten, Reaktionen, Bearbeiten, Löschen, Weiterleiten, Lesebestätigungen, Tipp- und Online-Status, @Erwähnungen, Standorte senden und anzeigen, Entwürfe pro Chat, Chatlisten-Filter, Emoji-Auswahl und Sternmarkierungen. Die Verfügbarkeit hängt vom Dienst und Chat ab. | **[Messenger conversations](Messenger-Modules)**. Replies, reactions, editing, deletion, forwarding, read receipts, typing and online status, @mentions, sending and viewing locations, per-chat drafts, chat filters, emoji picker and starred messages. Availability varies by service and chat. |
| **[Xplora-Uhr](Xplora-Uhr)**. Chat mit Medien und Sprachnachrichten, geräteübergreifende Kurztexte im Home-Assistant-Profil, Uhrenfreigaben, Ankunftsprüfung, Anrufe, Messwerte, Standortverlauf, Uhrensteuerung, Schulzeiten und Erinnerungen. | **[Xplora watch](Xplora-Watch)**. Chat with media and voice messages, quick phrases saved in your Home Assistant profile across devices, watch sharing, arrival checks, calls, readings, location history, watch controls, school times and reminders. |
| **[Untertitel, Protokolle & KI](Transkription-Protokolle-und-KI)**. Live-Untertitel, Transkription von Sprachnachrichten und Festnetzgesprächen, durchsuchbare Gesprächsprotokolle mit Export, KI-Zusammenfassungen und -Auswertung, KI-Antwortvorschläge und Übersetzungen im Direktchat, Brainstorm-Vorschläge und Wochenrückblick. | **[Captions, transcripts & AI](Transcription-Transcripts-and-AI)**. Live captions, transcription of voice messages and landline calls, searchable call transcripts with export, AI summaries and analysis, AI replies and translation in direct chats, Brainstorm suggestions and weekly reviews. |
| **[Anrufbuch, Statistik & Benachrichtigungen](Anrufbuch-Statistik-und-Push)**. Anrufverlauf, Anruf- und Messenger-Statistik, Push mit Aktionsschaltflächen, Echo-Ansagen, Präsenz, einzelne Kontakte oder Chats stummschalten, Ruhezeiten, Lautlos und Nicht stören. | **[Call log, statistics & alerts](Call-Log-Statistics-and-Push)**. Call history, call and messenger statistics, push with action buttons, Echo announcements, presence, muting individual contacts or chats, quiet hours, quiet mode and Do Not Disturb. |
| **[Automationen](Automationen-und-Beispiele) · [Datenschutz und Diagnose](Datenschutz-und-DSGVO)**. Automationsvorlagen und -aktionen, Ereignisse und Sensoren für eigene Automationen, Speicherdauer, Export eigener Daten und Diagnose-Downloads. | **[Automations](Automations-and-Examples) · [Privacy and diagnostics](Privacy-and-GDPR)**. Automation templates and actions, events and sensors for your own automations, retention settings, personal data export and diagnostics downloads. |
| **Neu in 1.0.0** · [Lokale Fragen am Hörer und Sonnenstand per Telefontaste](Festnetz-ueber-die-FRITZBox#lokale-fragen-am-hörer) | **New in 1.0.0** · [Local questions on the handset and sun position by keypad](Landline-via-FRITZBox#local-questions-on-the-handset) |

| 🇩🇪 Deutsch | 🇬🇧 English |
| :--- | :--- |
| **Nachschlagen** | **Reference** |
| 🎛️ [Einstellungen](Einstellungen) | 🎛️ [Settings](Settings) |
| 🛡️ [Datenschutz & DSGVO](Datenschutz-und-DSGVO) | 🛡️ [Privacy & GDPR](Privacy-and-GDPR) |
| [Fehler melden](Fehler-melden) | [Report a bug](Report-a-bug) |
| 🛠️ [Dienste & Ereignisse](Dienste-und-Ereignisse) | 🛠️ [Services & Events](Services-and-Events) |
| 🧩 [Entitäten & Speicher](Entitäten-und-Speicher) | 🧩 [Entities & Storage](Entities-and-Storage) |
| **Hilfe** | **Help** |
| 🩺 [Fehlerbehebung & FAQ](Fehlerbehebung-und-FAQ) | 🩺 [Troubleshooting & FAQ](Troubleshooting-and-FAQ) |
