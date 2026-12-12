# ChatAssistant im Vergleich

Stand: 10.12.2026 · Recherche für R4 und den Marketingstart am 11.01.2027

ChatAssistant verbindet Hauskommunikation und externe Chats in Home Assistant.
Auf einem Wandtablet können Haushaltsmitglieder andere Stationen anrufen und
beim Klingeln das Livebild sehen. In derselben Karte stehen Gesprächsprotokolle
und für Administratoren fünf optionale Messenger-Reiter zur Verfügung. Die
verglichenen Projekte decken Teile dieses Ablaufs ab. In ihren Dokumentationen
findet sich keine gleichwertige Kombination in einer Home-Assistant-Karte.
[ChatAssistant-Funktionsübersicht][ca-funktionen]

## ChatAssistant als Vergleichsbasis

- **Betrieb und Kosten.** Selbst gehostet in Home Assistant, laut Projekt unter
  MIT-Lizenz. Für lokale Stationsanrufe ist kein ChatAssistant-Cloudkonto nötig.
  WhatsApp und Signal nutzen bei Aktivierung lokale Zusatzkomponenten und die
  Server der jeweiligen Dienste. Telegram, Matrix und Discord haben eigene
  Anbindungen. Die fünf Dienste sind einzeln zuschaltbar und bleiben in
  getrennten Admin-Reitern. [Projekt und Lizenz][ca-lizenz], [Messenger-Module][ca-messenger]
- **Gegensprechen und Türklingel.** Wandtablets und andere Browser-Stationen
  können sich per Audio oder Video anrufen, einen Rundruf starten oder sich in
  einer Hauskonferenz verbinden. Ein Klingelereignis öffnet auf ausgewählten
  verbundenen Stationen das Live-Overlay, optional auf allen offenen
  Home-Assistant-Seiten der Station. Je nach Profil kann die Station ein
  freigegebenes Türöffner-Skript nach Bestätigung auslösen. Bei geschlossener
  App übernimmt eine separat eingerichtete Push-Benachrichtigung.
  [Gegensprechanlage][ca-intercom], [Türklingel][ca-tuer]
- **Protokolle und Datenschutz.** Live-Untertitel und Gesprächsprotokolle setzen
  Zustimmung voraus. Die Textprotokolle liegen in Home Assistant und lassen sich
  als TXT, Markdown oder VTT exportieren. Mit lokaler Spracherkennung bleibt
  die Transkription im Heimnetz. Externe STUN-Server sind voreingestellt und
  abschaltbar. Bei aktivierten Fern-, Push-, Messenger- oder Cloud-Funktionen
  sind je nach Einstellung weitere Dienste am Datenfluss beteiligt.
  [Transkription][ca-protokolle], [Datenschutz][ca-datenschutz], [Standardeinstellungen][ca-standards]

## Messenger und Bridges

| Projekt | Was es löst und wo es mehr bietet | Lizenz, Kosten, Betrieb und Datenschutz | Vorteil von ChatAssistant |
| --- | --- | --- | --- |
| **Beeper** | Gemeinsamer Posteingang für viele Dienste auf Desktop und Mobilgeräten. Der Dienst bietet unter anderem mehrere Konten pro Netz und je nach Tarif zusammengeführte Direktchats derselben Person. [FAQ][beeper], [Tarife und Funktionen][beeper-plus] | Kommerzieller Client mit quelloffenen Bridge-Komponenten. Bis zu fünf Konten gratis, Plus ab 9,99 US-Dollar pro Monat laut FAQ. Je nach Netz verarbeitet eine On-Device-Verbindung Nachrichten am Endgerät. Bei Cloud-Verbindungen übernimmt Beeper die Bridge. Eigene Bridges sind möglich, der unterstützte Beeper-Client-Betrieb bleibt an ein Beeper-Konto gebunden. [FAQ][beeper], [Verbindungstypen][beeper-daten], [Self-Hosting][beeper-self] | Gegensprechanlage, Klingel-Overlay und Gesprächsprotokolle stehen direkt neben den Messenger-Reitern im Dashboard. |
| **mautrix-Bridges** | Binden etwa WhatsApp, Telegram und Signal an Matrix an. Wer schon Matrix nutzt, kann externe Chats in geeigneten Matrix-Clients als Räume bedienen. [Bridge-Dokumentation][mautrix] | Die drei genannten Bridges sind AGPL-3.0-lizenziert. Eigenbetrieb ohne Lizenzgebühr ist möglich, Infrastruktur und Wartung fallen an. Je nach Bridge gibt es öffentliche Instanzen oder Beeper als Dienst. Bei konfigurierter Ende-zu-Bridge-Verschlüsselung ist die Bridge der Entschlüsselungspunkt. Auf der Fremdnetzseite gelten die Regeln des jeweiligen Dienstes. [WhatsApp][mautrix-wa], [Telegram][mautrix-tg], [Signal][mautrix-signal], [Verschlüsselung][mautrix-e2be] | Die fünf ChatAssistant-Module können ohne gemeinsamen Matrix-Homeserver als Vermittler betrieben werden. Für direkt eingebundene Messenger braucht es keinen zusätzlichen Matrix-Client. |
| **Matrix-Bridges allgemein** | Verbinden Matrix-Räume mit Drittplattformen, etwa IRC oder XMPP. Das Ökosystem eignet sich für föderierte Communities mit eigener Server- und Client-Wahl. Funktionsumfang und Verhalten hängen von der jeweiligen Bridge ab. [Bridge-Verzeichnis][matrix-bridges], [Föderation][matrix-konzepte] | Matrix ist ein offener Standard. Komponenten haben eigene Lizenzen, etwa Apache-2.0 für die IRC-Bridge und AGPL-3.0 oder eine kommerzielle Lizenz für Synapse. Eigenbetrieb ist möglich. Der öffentliche Homeserver bietet kostenlose und kostenpflichtige Tarife. Welche Betreiber Daten erhalten und wo Inhalte entschlüsselt werden, hängt von Raum, Föderation und Bridge ab. [IRC-Bridge][matrix-irc], [Synapse][matrix-synapse], [Homeserver-Tarife][matrix-preise], [Verschlüsselung am Beispiel mautrix][mautrix-e2be] | Der Einstieg für Hauskommunikation erfolgt über Home Assistant und dessen Benutzer und Entitäten. ChatAssistant kann über sein Matrix-Modul auch unverschlüsselte Matrix-Räume mit Bridges anzeigen. [Messenger-Module][ca-messenger] |
| **Ferdium** | Desktop-App für mehrere Webdienste in Arbeitsbereichen. Rezepte machen weitere Dienste einbindbar. Das ist besonders nützlich, wenn auch E-Mail oder andere Webwerkzeuge in dasselbe Fenster sollen. [Funktionen][ferdium], [FAQ][ferdium-faq] | Kostenlos, Desktop-App unter Apache-2.0, optionaler selbst hostbarer Sync-Server unter MIT. Kontoloser Betrieb hält die Ferdium-App-Daten lokal. Bei der Nutzung der eingebundenen Dienste bleiben deren Server und Datenschutzregeln relevant. [Desktop-App][ferdium-app], [Server][ferdium-server], [Serverlizenz][ferdium-lizenz], [Datenschutz][ferdium-daten] | Die Chat-Reiter laufen im vorhandenen Dashboard. Auf einem Wandtablet kann dieselbe Oberfläche auch Hausanrufe und Klingelereignisse anzeigen. |
| **Franz 6** | Desktop-Arbeitsbereiche für Chat und E-Mail, mit dienstübergreifender Organisation und je nach Tarif wiederverwendbaren Textbausteinen. [Tarife und Funktionen][franz-preise] | Franz 6 ist proprietär. Franz 5 bleibt unter Apache-2.0 verfügbar. Starter ist gratis, Pro, Max und Lifetime sind kostenpflichtig. Der Client läuft lokal, die angebotene Konfigurationssynchronisierung über Franz Cloud. Nachrichtenverläufe und Logins der eingebundenen Dienste gehören laut Anbieter nicht zum Franz-Sync. Bei aktivierter Cloud-KI können relevante Inhalte an den KI-Anbieter gehen. [Produktgeschichte][franz-version], [Franz 5][franz-alt], [Sync][franz-sync], [Datenschutz][franz-daten] | Aus der Karte lassen sich direkt Hausstationen erreichen, Klingelbilder anzeigen und nach Zustimmung erstellte Gesprächsmitschriften öffnen. |

## Home-Assistant-nahe Lösungen

| Projekt | Was es löst und wo es mehr bietet | Lizenz, Kosten, Betrieb und Datenschutz | Vorteil von ChatAssistant |
| --- | --- | --- | --- |
| **Telegram Bot (Home Assistant Core)** | Bot-Nachrichten, Fotos, Inline-Schaltflächen und Ereignisse für Automationen. Für einen interaktiven Alarm mit Rückkanal kann der Bot eigenständig eingesetzt werden. [Integration][ha-telegram] | Apache-2.0 als Teil von Home Assistant Core. Eigenbetrieb in Home Assistant, Bot und Verarbeitung über die Telegram Bot API. Telegram bietet die gewöhnliche Bot-Plattform kostenlos an. [Core][ha-core], [Telegram-Bots][telegram-bots] | Der Telegram-Reiter nutzt ein eigenes Benutzerkonto per MTProto und kann bestehende Chats mit Verlauf und Suche anzeigen. Ein separat eingerichteter Bot kann zusätzlich Türklingelbilder und Schnellaktionen senden. [Messenger][ca-messenger], [Türklingel][ca-tuer] |
| **WAHA WhatsApp für Home Assistant (Community)** | WhatsApp-Benachrichtigungen über native `notify`-Entitäten. Eingehende Nachrichten, Reaktionen und Umfrageantworten können als Auslöser für eigene Abläufe dienen. [Integration][ha-wa] | Integration unter Apache-2.0, WAHA im Eigenbetrieb. WAHA bietet seine bisherigen Plus-Funktionen laut Projekt seit Version 2026.6.1 kostenlos im Core an. Das lokale Gateway ist ein gekoppeltes Gerät, WhatsApp bleibt am Transport beteiligt. [Integration][ha-wa], [WAHA-Versionen][waha-kosten] | Ein bedienbarer WhatsApp-Reiter mit Verlauf, Suche und Mediengalerie ergänzt die Stationsanrufe und Türklingel in derselben Karte. [Messenger][ca-messenger] |
| **Signal Messenger (Home Assistant Core)** | Benachrichtigungen an Personen und Gruppen. Die REST-API lässt sich zusätzlich für eingehende Automationsauslöser nutzen. [Integration][ha-signal] | Apache-2.0 in Core, MIT für den REST-API-Wrapper. Die beiden Komponenten können ohne Lizenzgebühr selbst betrieben werden. Das lokale Gateway verarbeitet Signal-Nachrichten als Teilnehmer und verbindet sich mit dem Signal-Dienst. [Core][ha-core], [REST-API][ha-signal-api] | Im Signal-Reiter können Administratoren Unterhaltungen lesen und beantworten. Der begrenzte lokale Verlauf macht frühere Nachrichten in der Karte zugänglich. [Messenger][ca-messenger] |
| **VoIP Stack für Home Assistant und ESPHome** | SIP-Telefonanlage mit Browser-Nebenstellen, Anrufen zwischen Räumen und Audio/Video an SIP-Türen. Stärken sind die Einbindung von SIP-/ESPHome-Geräten, Rufgruppen, Weiterleitung und Mailbox. [Projekt][ha-voip] | MIT, lokal in Home Assistant betreibbar. Ein für externe Telefonie angebundener SIP-Anbieter ist optional und kann Kosten verursachen sowie am Ruf beteiligt sein. [Projekt][ha-voip] | Für Browser-Stationen im Haus genügt die eigene WebRTC-Gegensprechanlage mit Home Assistant als Signalisierung. Messenger, Klingelbild und Textprotokolle ergänzen die Stationsanrufe. [Gegensprechanlage][ca-intercom] |
| **HA Intercom für Asterisk** | Browser-Türsprechstelle für passende SIP-Türen, mit Vollbildkarte, Türbedienung und optionaler Video-Mailbox. Die Mailbox kann Klingelclips für eine spätere Sichtung speichern. [Projekt][ha-intercom] | MIT für die Integration. Asterisk, Browser-SIP und go2rtc werden separat eingerichtet und können lokal laufen. Bei aktivierter Mailbox fallen gespeicherte Bild- und Tonaufnahmen an. [Projekt][ha-intercom] | Die Klingelprofile verbinden Home-Assistant-Klingelsignale mit einer Kamera-Entität. Das Overlay ergänzt eine laufende Hauskonferenz oder ein Festnetzgespräch und erzeugt dabei kein zusätzliches Videoarchiv. [Türklingel][ca-tuer] |
| **WebRTC Camera mit go2rtc** | Dashboard-Karte für schnelle Live-Streams aus vielen Quellen mit verschiedenen Wiedergabemodi. Bei einer kompatiblen Kameraquelle ist Gegensprechen mit der Kamera möglich. [WebRTC Camera][ha-webrtc], [go2rtc][go2rtc] | Beide Komponenten unter MIT und lokal betreibbar. Datenwege hängen von Kameraquelle, Verbindungsart und Fernzugriff ab. Bei Gegensprechen wird zusätzlich das Browser-Mikrofon genutzt. [WebRTC Camera][ha-webrtc], [go2rtc][go2rtc] | In ChatAssistant richten sich Klingelereignis, Zielstationen, Live-Overlay und optionaler Türöffner nach dem Klingelprofil. go2rtc kann dabei als Streamquelle dienen. [Türklingel][ca-tuer] |

## Ideen zur Übernahme

1. **Gemeinsame Ansicht für ungelesene Chats.** Nach dem Vorbild von Beeper eine
   Übersicht anbieten, die in den jeweiligen Reiter oder Chat springt. Auf dem
   Tablet sind dadurch weniger Reiterwechsel nötig. Die Ansicht kann zunächst auf
   vorhandenen Statusdaten aufbauen und auf Administratoren beschränkt bleiben.
   [Beeper][beeper], [Messenger-Funktionsvergleich][ca-messenger-vergleich]
2. **Favoriten und Ansichten je Station.** Wie bei den Arbeitsbereichen von
   Ferdium lassen sich häufig benötigte Ziele bündeln. Auf einem Flurtablet
   könnten Klingel und Hausstationen vorne stehen, auf einem Admin-Gerät auch
   Messenger. Die bestehenden Zugriffsrechte gelten für jede Ansicht.
   [Ferdium][ferdium]
3. **Verbindungsstatus und Reparaturhinweis pro Modul.** Nach dem Vorbild der
   Beeper-Hilfe bei Abmeldung oder Verbindungsfehler zeigen, welches Modul
   betroffen ist und ob erneutes Koppeln, Anmelden oder ein Gateway-Check hilft.
   Das verkürzt die Fehlersuche, ohne Chat- oder Sitzungsdaten anzuzeigen.
   [Beeper-Fehlerhilfe][beeper-hilfe]
4. **Streamdiagnose beim Testklingeln.** Das vorhandene Testklingeln meldet,
   auf wie vielen Geräten das Overlay angezeigt wurde. Nach dem Vorbild von
   go2rtc könnte die Karte zusätzlich anzeigen, ob am jeweiligen Gerät ein
   Standbild oder Livevideo ankommt und welche Bildquelle tatsächlich genutzt
   wird. Das macht den Rückfall auf die Home-Assistant-Kamera sichtbar.
   [go2rtc][go2rtc], [Testklingeln][ca-testklingeln]

[ca-funktionen]: ../README_de.md#-funktionen-im-überblick
[ca-lizenz]: ../README_de.md#-dokumentation--links
[ca-standards]: ../README_de.md#-was-verlässt-das-haus
[ca-datenschutz]: ../PRIVACY_de.md
[ca-intercom]: ../README_de.md#-hauskonferenz--gegensprechanlage
[ca-messenger]: ../wiki/Messenger-Module.md
[ca-protokolle]: ../README_de.md#️-transkription-protokolle--ki
[ca-tuer]: ../wiki/Türklingel.md
[ca-messenger-vergleich]: MESSENGER_FEATURES.md
[ca-testklingeln]: ../custom_components/chatassistant/doorbell.py
[beeper]: https://www.beeper.com/faq
[beeper-plus]: https://help.beeper.com/en_US/beeper-plus-and-beeper-plus-plus-faqs
[beeper-daten]: https://help.beeper.com/en_US/troubleshooting/beeper-on-device-vs-beeper-cloud-what-goes-to-beeper-servers
[beeper-self]: https://help.beeper.com/en_US/troubleshooting/what-beeper-self-hosting-does-and-which-account-it-uses
[beeper-hilfe]: https://help.beeper.com/en_US/troubleshooting/common-issues-and-how-to-report-bugs
[mautrix]: https://docs.mau.fi/bridges/
[mautrix-wa]: https://github.com/mautrix/whatsapp
[mautrix-tg]: https://github.com/mautrix/telegram
[mautrix-signal]: https://github.com/mautrix/signal
[mautrix-e2be]: https://docs.mau.fi/bridges/general/end-to-bridge-encryption.html
[matrix-bridges]: https://matrix.org/ecosystem/bridges/
[matrix-konzepte]: https://matrix.org/docs/matrix-concepts/elements-of-matrix/
[matrix-irc]: https://github.com/matrix-org/matrix-appservice-irc
[matrix-synapse]: https://github.com/element-hq/synapse
[matrix-preise]: https://matrix.org/homeserver/pricing/
[ferdium]: https://ferdium.org/
[ferdium-faq]: https://ferdium.org/faq
[ferdium-app]: https://github.com/ferdium/ferdium-app
[ferdium-server]: https://github.com/ferdium/ferdium-server
[ferdium-lizenz]: https://github.com/ferdium/ferdium-server/blob/main/LICENSE
[ferdium-daten]: https://ferdium.org/privacy-policy
[franz-preise]: https://meetfranz.com/de/pricing
[franz-version]: https://meetfranz.com/about
[franz-alt]: https://github.com/meetfranz/franz
[franz-sync]: https://meetfranz.com/support/how-franz-sync-works
[franz-daten]: https://meetfranz.com/de/privacy
[ha-core]: https://github.com/home-assistant/core
[ha-telegram]: https://www.home-assistant.io/integrations/telegram_bot/
[telegram-bots]: https://core.telegram.org/bots/faq
[ha-wa]: https://github.com/sebastian-greco/home-assistant-whatsapp
[waha-kosten]: https://waha.devlike.pro/docs/how-to/waha-plus/
[ha-signal]: https://www.home-assistant.io/integrations/signal_messenger/
[ha-signal-api]: https://github.com/bbernhard/signal-cli-rest-api
[ha-voip]: https://github.com/n-IA-hane/esphome-intercom
[ha-intercom]: https://github.com/Dronedale/ha-intercom
[ha-webrtc]: https://github.com/AlexxIT/WebRTC
[go2rtc]: https://github.com/AlexxIT/go2rtc
