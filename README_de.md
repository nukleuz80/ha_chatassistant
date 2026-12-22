<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

ChatAssistant ist eine Video- und Sprach-Gegensprechanlage, Türklingelzentrale und Messenger für Home Assistant. Im Dashboard kannst du anrufen und chatten, sehen, wer vor der Tür steht, und Festnetz, Messenger-Konten oder eine Xplora-Uhr einbinden.

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Integration hinzufügen](https://img.shields.io/badge/Home%20Assistant-Integration%20hinzuf%C3%BCgen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/badge/Release-v1.0.0--rc.1-blue.svg?style=flat-square)](CHANGELOG_de.md)
[![Datenschutz](https://img.shields.io/badge/DSGVO-Datenschutzrichtlinie-green.svg?style=flat-square)](PRIVACY_de.md)
[![Wiki](https://img.shields.io/badge/Doku-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)
![Vibe Coded](https://img.shields.io/badge/Entwickelt%20mit-Vibe%20Coding-ff69b4?style=flat-square)

</div>

## Was ChatAssistant kann

| Funktion | Was du damit machen kannst |
| --- | --- |
| [Gegensprechanlage & Direktchat](https://github.com/nukleuz80/ha_chatassistant/wiki/Lokale-Gegensprechanlage-und-Hauskonferenz) | Sprach- und Videoanrufe, Rundruf, Hauskonferenzen mit Gästen und Tonsteuerung pro Teilnehmer. Verschlüsselter Direktchat mit Text, Medien, Sprachnachrichten, Reaktionen, Antworten, Anheften, Bearbeiten, Löschen, Weiterleiten und Merken in Brainstorm oder Aufgabenlisten. |
| [Dashboard & Anrufsteuerung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung) | Seitenleiste oder Dashboard-Karte als Kachel, Detailansicht oder Kiosk, schwebendes Anruffenster, 🧪 Bildschirm teilen im Video-Anruf (Desktop-Browser, Ansehen auch am Handy), Ton- und Kamerasteuerung, Live-Gesichtseffekte und eigene Klingeltöne. |
| [Türklingel & Kameras](https://github.com/nukleuz80/ha_chatassistant/wiki/Türklingel) | Livebilder und Kamera-Reiter, Einblendung beim Klingeln, Besucherfotos, Türöffner, Schnellantworten und Handy-Benachrichtigungen. |
| [Freunde & Raum-Codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen) | Anrufe und Chats zwischen Home-Assistant-Installationen, PIN-geschützte Freundeseinladungen, Raum-Codes mit QR-Einladung und optionaler TURN-Relay. |
| [Festnetz & SIP](https://github.com/nukleuz80/ha_chatassistant/wiki/Festnetz-ueber-die-FRITZBox) | Ein- und ausgehende Anrufe über FRITZ!Box oder einen SIP-Anbieter, Telefonbuchabgleich per FRITZ!Box oder CardDAV, Kontaktauswahl in unterstützten Handy-Browsern, Leitungswahl, Halten und Weitervermitteln. |
| [Messenger-Konten](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) | Telegram, WhatsApp (WAHA), Signal, 🧪 Discord und Matrix. Anhänge, Sprachnachrichten, Suche, Mediengalerie, optionales lokales Archiv, WhatsApp-Verlaufsimport, geplante Nachrichten, Vorlesen und 🧪 Messenger per Sprache über Assist („Schick eine Nachricht an Anna …“, „Was hat Anna geschrieben?“, „Antworte …“; einschaltbar unter Vorlesen; getippt nur für Admins, am Sprachsatelliten für alle im Raum). |
| [Messenger-Unterhaltungen](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) | Antworten, Reaktionen, Bearbeiten, Löschen, Weiterleiten, Lesebestätigungen, Tipp- und Online-Status, @Erwähnungen, Standorte senden und anzeigen, Entwürfe pro Chat, Chatlisten-Filter, Emoji-Auswahl und Sternmarkierungen. Die Verfügbarkeit hängt vom Dienst und Chat ab. |
| [Xplora-Uhr](https://github.com/nukleuz80/ha_chatassistant/wiki/Xplora-Uhr) | Chat mit Medien und Sprachnachrichten, geräteübergreifende Kurztexte im Home-Assistant-Profil, Uhrenfreigaben, Anrufe, Messwerte, Standortverlauf, Uhrensteuerung, Schulzeiten und Erinnerungen. |
| [Untertitel, Protokolle & KI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI) | Live-Untertitel, Transkription von Sprachnachrichten und Festnetzgesprächen, durchsuchbare Gesprächsprotokolle mit Export, KI-Zusammenfassungen und -Auswertung, KI-Antwortvorschläge und Übersetzungen im Direktchat, Brainstorm-Vorschläge und Wochenrückblick. |
| [Anrufbuch, Statistik & Benachrichtigungen](https://github.com/nukleuz80/ha_chatassistant/wiki/Anrufbuch-Statistik-und-Push) | Anrufverlauf, Anruf- und Messenger-Statistik, Push mit Aktionsschaltflächen, Echo-Ansagen, Präsenz, einzelne Kontakte oder Chats stummschalten, Ruhezeiten, Lautlos und Nicht stören. |
| [Automationen](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele) · [Datenschutz und Diagnose](https://github.com/nukleuz80/ha_chatassistant/wiki/Datenschutz-und-DSGVO) | Automationsvorlagen und -aktionen, Ereignisse und Sensoren für eigene Automationen, Speicherdauer, Export eigener Daten und Diagnose-Downloads. |

Linkvorschauen in den Messenger-Chats holt Home Assistant direkt von der verlinkten Seite. Abschalten kannst du das unter **Datenschutz & Speicherdauer → Lokale Linkvorschau abrufen**.

**Funktionswünsche sind ausdrücklich willkommen!** Fehlt dir etwas in ChatAssistant? [Eröffne ein neues Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) und erzähl uns, was dir helfen würde.

**🧪 Experimentell** · Diese Funktionen liefen in Tests, sind aber auf echten Geräten noch nicht breit erprobt. Dazu gehören die Bildschirmfreigabe mit und ohne Ton (auch mit Freunden), die Echo-Lautstärke nach Uhrzeit samt Ausnahmen, passive Stationen und die Erreichbarkeit auf allen HA-Seiten sowie das Discord-Modul.

**Wie läuft es bei dir?** [Berichte in einem neuen Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new), was klappt und wo es hakt. Nenne bitte dein Gerät und den Browser oder die App. Besonders helfen uns Erfahrungen mit experimentellen Funktionen.

## Babyphone (experimentell)

Öffne die Karte auf beiden Geräten über HTTPS. Wähle auf der Kamerastation **Babyphone** und markiere die Stationen, die zusehen dürfen und bei Geräuschen klingeln sollen. Tippe auf **Babyphone starten** und erlaube Kamera und Mikrofon. Zum Zuschauen öffnest du auf einer ausgewählten Station **Babyphone → Ansehen und hören**. Bild und Ton laufen direkt über lokales WebRTC. Nach einem Verbindungsabbruch musst du die Station erneut freigeben, indem du das Babyphone neu startest.

**Bildschirm abdunkeln** lässt Status und Stopptaste sichtbar. Lass die Seite im Vordergrund und das Gerät entsperrt. Prüfe vorab Ton und Alarm, besonders nach einem Dienststart. Browser können die Geräuscherkennung oder Wiedergabe bis zum Antippen pausieren. Die Erkennung kann Weinen überhören oder andere Geräusche verwechseln. Verlasse dich zur Aufsicht nicht allein darauf.

Beim Start lädt die Kamera das mitgelieferte YAMNet-Modell lokal. Laute Geräusche führen nur bei erkanntem Weinen über mindestens zwei Sekunden zum Alarm. Fällt die Erkennung aus, zeigt die Karte den Wechsel auf Lautstärke an. Unter **Hausfunk & Karte → Babyphone** kann ein Frigate-Binärsensor Alarme bestätigen oder zusätzlich selbst auslösen.

Empfindlichkeit, Mindestdauer und Alarmpause sind einstellbar. Am Hub kannst du die Binärsensoren für Aktivität und Geräusch (5 Sekunden) einschalten. Über [`chatassistant.babyphone`](https://github.com/nukleuz80/ha_chatassistant/wiki/Dienste-und-Ereignisse#chatassistantbabyphone) können Administratoren starten, stoppen und optional eine allgemeine Meldung per Handy-Push, Xplora oder Echo senden. Diese externen Kanäle sind ab Werk aus.

**Lokales Nachtrainieren.** Wenn ein Administrator das Babyphone startet, können die freigegebenen Stationen und ausgewählten Handys den letzten YAMNet-Alarm mit **Stimmt** oder **Fehlalarm** bewerten. **Weinen wurde übersehen** markiert die ausgewerteten Fenster der letzten zehn Sekunden. Der Vorfilter kann sehr leise Geräusche aussortieren.

Die Kamera puffert etwa 15 Sekunden YAMNet-Merkmale (Embeddings) und den letzten Alarm im Arbeitsspeicher. Erst eine Rückmeldung überträgt die Merkmale an Home Assistant. In `.storage` bleiben höchstens 2.000 Beispiele mit Bewertung, Zeit und Kamerastation als Raum sowie die persönlichen Gewichte. Es gibt keine Tonaufnahmen. Die Merkmale gehen weder an Dritte noch an eine KI und fehlen in Diagnose-Downloads. [Training und Zurücksetzen](https://github.com/nukleuz80/ha_chatassistant/wiki/Dienste-und-Ereignisse#chatassistantbabyphone_retrain) sind auch als Admin-Aktionen verfügbar.

## Autonomer Türassistent

**🧪 Experimentell** · Diese Funktion ist neu und kann sich noch ändern. Wir freuen uns über [Rückmeldungen auf GitHub](https://github.com/nukleuz80/ha_chatassistant/issues/new).

Beim Klingeln fragt der Assistent, wer da ist, und meldet dir zum Beispiel eine Paketlieferung. **Er öffnet die Tür nie automatisch.**

Wähle pro Türklingel **Aus**, **Assistiert** (über eine Station) oder **Autonom** (Gespräch direkt an der Klingel). Für den autonomen Betrieb brauchst du eine Eufy-Klingel mit Gegensprechen über `eufy-security-ws`, FFmpeg und eine Assist-Pipeline mit Spracherkennung (STT) und Sprachausgabe (TTS). Der Ton wurde an der Eufy T8200 getestet. Der Alltagstest steht noch aus.

[Station einrichten und Gesprächsablauf testen](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomer-Türassistent)

## Familiengruppe

**🧪 Experimentell** · Diese Funktion ist neu und kann sich noch ändern. Wir freuen uns über [Rückmeldungen auf GitHub](https://github.com/nukleuz80/ha_chatassistant/issues/new).

Mit einer Brücke verbindest du zwei bis acht bestehende Chats, auch über verschiedene Messenger hinweg. Richte die Messenger ein und wähle als Administrator in der Karte **Brücke anlegen**. Nachrichten aus einem teilnehmenden Chat werden an die anderen weitergeleitet.

Jeder eingeladene Chat hat sieben Tage Zeit, mit **JA** zuzustimmen oder mit **NEIN** abzulehnen. Erst nach der Zustimmung werden Nachrichten weitergeleitet. Mit **STOPP** kann ein Chat jederzeit aussteigen.

## Live-Übersetzung

**🧪 Experimentell** · Diese Funktion ist neu und kann sich noch ändern. Wir freuen uns über [Rückmeldungen auf GitHub](https://github.com/nukleuz80/ha_chatassistant/issues/new).

Wähle in den Integrationsoptionen unter **Transkription & Live-Übersetzung** eine **KI-Aufgabe für Übersetzungen** und die **Haussprache**. Ohne KI-Aufgabe bleibt die Übersetzung aus. Bei einer Cloud-KI erhält der Anbieter die Texte.

Wähle im Nachrichtenmenü **Übersetzen** oder aktiviere die automatische Übersetzung. Dann siehst du auch bei Anrufen die Übersetzung unter den fremdsprachigen Untertiteln der anderen, sobald alle der Mitschrift zugestimmt haben.

## Bildschirmfotos

<img src="images/doc_start_desktop.png" alt="Startansicht mit Stationen und Schaltflächen für Chat, Sprach- und Videoanrufe" width="650">

<img src="images/doc_direct_chat_mobile.png" alt="Direktchat mit einer Beispielnachricht und Schaltflächen für Text, Anhänge und Sprachnachrichten" width="300">

<img src="images/doc_screen_share_view_desktop.png" alt="Videoanruf, in dem die Gegenseite ihren Bildschirm mit einem Diagramm teilt" width="650">

## Installieren

Du brauchst Home Assistant ab 2026.11.0. Öffne dein Dashboard über HTTPS, damit du Mikrofon und Kamera nutzen kannst.

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

- **Marketplace.** Nutze den Button oben oder füge `https://github.com/nukleuz80/ha_chatassistant` als benutzerdefiniertes Repository vom Typ **Integration** hinzu. Lade ChatAssistant herunter und starte Home Assistant neu.
- **Manuell.** Lade `chatassistant.zip` aus dem [neuesten stabilen Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) herunter, entpacke den Inhalt nach `/config/custom_components/chatassistant/` und starte Home Assistant neu.

Die [Installationsanleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-und-Einrichtung) erklärt Updates, optionale Apps und das [Entfernen](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-und-Einrichtung#7-chatassistant-entfernen).

## In fünf Minuten loslegen

1. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen**, wähle **ChatAssistant** und bestätige den ersten Dialog.
2. Wähle unter **Ort** die eigene Seite **ChatAssistant** in der Seitenleiste oder ein Dashboard. Beim Dashboard wählst du anschließend die **Ansicht**.
3. Öffne die Karte auf zwei Geräten über HTTPS. Tippe oben in der Karte auf die Standortmarkierung, um den Gerätenamen zu ändern.
4. Öffne **Chat** und tippe bei der anderen Station auf **Sprachanruf** (Hörer). Auf schmalen Bildschirmen findest du den Knopf unter **⋮ Aktionen**. Wähle am zweiten Gerät **Nur Audio annehmen**. Erlaube auf beiden Geräten den Mikrofonzugriff, wenn der Browser danach fragt.

Optionale Module findest du unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**.

Im [Schnellstart](https://github.com/nukleuz80/ha_chatassistant/wiki/Schnellstart) findest du Bilder und Hinweise zum Audiotest.

## Beispiele für den Alltag

- **An der Haustür** startet ein [Video-Rundruf](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele#1-türklingel-löst-rundruf-aus), sobald jemand klingelt. Wer gerade Zeit hat, nimmt ab.
- **Im Kinderzimmer** zeigt das Tablet [ab 20 Uhr Anrufe lautlos an](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele#4-kinderzimmer-abends-automatisch-lautlos-schalten). Morgens klingelt es wieder.
- **Bei einer Lieferung** meldet der [Kontakt der Paketbox](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele#6-paketbox-meldet-sich-an-allen-lokalen-stationen) das Öffnen an alle lokalen Stationen.
- **Am Wandtablet** kannst du Nachrichten aus einem unverschlüsselten [Matrix-Raum](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module#matrix-einrichten) lesen und beantworten.

## Geräte und Fehlerbehebung

Prüfe vor der Einrichtung die [unterstützten Geräte und bekannten Grenzen](https://github.com/nukleuz80/ha_chatassistant/wiki/Fehlerbehebung-und-FAQ#unterstützte-geräte-und-bekannte-grenzen). Die [Entitätenübersicht](https://github.com/nukleuz80/ha_chatassistant/wiki/Entitäten-und-Speicher#datenaktualisierung) erklärt, wann sich die Werte ändern. [Die Station ist sichtbar, klingelt aber nicht?](https://github.com/nukleuz80/ha_chatassistant/wiki/Fehlerbehebung-und-FAQ#meine-station-ist-sichtbar-klingelt-aber-nicht)

## Was verlässt das Haus?

Ton und Bild zwischen lokalen Stationen laufen normalerweise direkt zwischen deinen Geräten über verschlüsseltes WebRTC. Mit den Standardeinstellungen kann WebRTC Cloudflare STUN kontaktieren, um deine öffentliche IP-Adresse zu ermitteln. Unter **Datenschutz & Speicherdauer → Lokal / eigener TURN** kannst du die eingebauten öffentlichen STUN-Server abschalten. Wenn du Freunde, Raum-Codes, Messenger, Xplora oder Cloud-Dienste für Sprache, KI, Push oder Echo-Ansagen verwendest, gehen die jeweiligen Verbindungsdaten oder Inhalte an den anderen Haushalt oder Anbieter. [Datenschutz im Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki/Datenschutz-und-DSGVO)

[Welche Daten wohin gehen und wie du Verbindungen abschaltest](docs/DATENFLUSS.md)

## Warum es ChatAssistant gibt – und warum du es prüfen sollst

Ich habe ChatAssistant für mein eigenes Zuhause gebaut. Ich wollte Gegensprechanlage, Türklingel und Messenger in einer Integration haben, ohne auf eine Cloud angewiesen zu sein. Bei mir läuft ChatAssistant jeden Tag. Vielleicht hilft es dir auch. Deshalb stelle ich es hier frei zur Verfügung. Ob du es nutzt, anpasst oder es lässt, entscheidest du selbst.

Ich entwickle ChatAssistant mit KI-Unterstützung und lade dich ausdrücklich ein, selbst hinzuschauen. **Schick deine eigene KI in dieses Repository.** Lass sie den Code prüfen, die beschriebenen [Datenflüsse](docs/DATENFLUSS.md) mit dem Code vergleichen und nach Schwachstellen suchen. Jeder Fund hilft mir, ChatAssistant für alle besser zu machen.

- Hast du einen Fehler gefunden, eine Idee oder eine Frage? [Eröffne gern ein Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new/choose).
- Vermutest du eine Sicherheitslücke? Bitte [melde sie vertraulich](https://github.com/nukleuz80/ha_chatassistant/security/advisories/new), damit niemand gefährdet wird, bevor ich die Lücke schließen kann. Ich antworte dir innerhalb von 7 Tagen und danke dir auf Wunsch im Changelog. [Mehr zur Meldung](SECURITY.md#sicherheit-melden)

## Transkription komplett lokal

ChatAssistant nutzt die Spracherkennung (STT) von Home Assistant. Die gewählte Engine entscheidet, ob Audio das Haus verlässt. Bei Cloud-Engines wie Nabu Casa, Google oder OpenAI erhält der Anbieter das Audio.

1. Installiere die **Whisper**-App in Home Assistant. Wähle für Deutsch `de` und das Modell `small` oder `medium-int8`. Starte die App.
2. Richte unter **Einstellungen → Geräte & Dienste** die entdeckte **Wyoming**-Integration für Whisper ein.
3. Wähle in **ChatAssistant → Konfigurieren → KI & Mitschrift → Transkription** ausdrücklich **Whisper** und für Untertitel **Nur Home Assistant**. So springt bei einem Ausfall keine Browser-Spracherkennung ein.

**Vosk** braucht weniger Ressourcen, erkennt freie Sprache aber meist weniger genau. **Speech-to-Phrase** eignet sich nur für feste Befehle. Die **KI-Zusammenfassung** verarbeitet das Transkript separat. Lass sie ausgeschaltet oder wähle einen lokalen Konversationsagenten wie Ollama mit einem lokal ausgeführten Modell.

## Hilfe und Community

Im öffentlichen Matrix-Raum [#chatassistant:matrix.org](https://matrix.to/#/#chatassistant:matrix.org) kannst du Fragen stellen und Tipps austauschen.

## Mehr im Wiki

[Dashboard-Karte und Bedienung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung) · [Dienste und Ereignisse](https://github.com/nukleuz80/ha_chatassistant/wiki/Dienste-und-Ereignisse) · [Freunde und Raum-Codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen) · [Protokolle und KI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI) · [FAQ und Fehlerbehebung](https://github.com/nukleuz80/ha_chatassistant/wiki/Fehlerbehebung-und-FAQ)

