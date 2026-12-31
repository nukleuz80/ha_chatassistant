<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

# ChatAssistant: Video-Gegensprechanlage, Türklingel und Babyphone für Home Assistant

ChatAssistant ist Video-Gegensprechanlage, Türklingelzentrale, Babyphone und Messenger für Home Assistant. Ruf an und chatte von Dashboard zu Dashboard, sieh, wer vor der Tür steht, und binde Festnetz (SIP oder FRITZ!Box), WhatsApp, Telegram, Signal, Matrix, Discord oder eine Xplora-Uhr ein.

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Integration hinzufügen](https://img.shields.io/badge/Home%20Assistant-Integration%20hinzuf%C3%BCgen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/github/v/release/nukleuz80/ha_chatassistant?include_prereleases&label=Release&style=flat-square)](CHANGELOG_de.md)
[![Datenschutz](https://img.shields.io/badge/DSGVO-Datenschutzrichtlinie-green.svg?style=flat-square)](PRIVACY_de.md)
[![Wiki](https://img.shields.io/badge/Doku-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![Anrufe: WebRTC-verschlüsselt](https://img.shields.io/badge/Anrufe-WebRTC--verschl%C3%BCsselt-green.svg?style=flat-square)](docs/DATENFLUSS.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)
![Vibe Coded](https://img.shields.io/badge/Entwickelt%20mit-Vibe%20Coding-ff69b4?style=flat-square)

</div>

## Das Wichtigste in Kürze

- **Anrufen von Raum zu Raum.** Jedes Tablet, Handy und jeder PC mit deinem Dashboard wird zur Sprechstelle mit Video und Chat.
- **Sehen, wer klingelt.** Das Livebild der Türklingel erscheint in der Karte, auf Wunsch auch auf allen anderen HA-Seiten.
- **Babyphone.** 🧪 Ein Tablet, Handy oder eine Kamera hört im Kinderzimmer mit und meldet, wenn dein Kind weint. Die Erkennung läuft lokal.
- **Alle Messenger an einem Ort.** Telegram, WhatsApp, Signal, Matrix und 🧪 Discord in derselben Karte.
- **Festnetz im Dashboard.** Telefonieren über FRITZ!Box oder SIP-Anbieter.
- **Lokal zuerst.** Gespräche im Haus laufen direkt und verschlüsselt zwischen deinen Geräten. Cloud-Dienste sind optional.

**Loslegen:** Klicke oben auf **Im Marketplace öffnen**, lade ChatAssistant herunter und starte Home Assistant neu. Danach geht es [in fünf Minuten weiter](#in-fünf-minuten-loslegen).

## Was ChatAssistant kann

| Funktion | Was du damit machen kannst |
| --- | --- |
| [Gegensprechanlage & Direktchat](https://github.com/nukleuz80/ha_chatassistant/wiki/Lokale-Gegensprechanlage-und-Hauskonferenz) | Sprach- und Videoanrufe, Rundruf, Hauskonferenzen mit Gästen und Tonsteuerung pro Teilnehmer. Verschlüsselter Direktchat mit Text, Medien, Sprachnachrichten, Reaktionen, Antworten, Anheften, Bearbeiten, Löschen, Weiterleiten und Merken in Brainstorm oder Aufgabenlisten. |
| [Dashboard & Anrufsteuerung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung) | Seitenleiste oder Dashboard-Karte als Kachel, Detailansicht oder Kiosk, schwebendes Anruffenster, 🧪 Bildschirm teilen im Video-Anruf (Desktop-Browser, Ansehen auch am Handy), Ton- und Kamerasteuerung, Live-Gesichtseffekte und eigene Klingeltöne. |
| [Türklingel & Kameras](https://github.com/nukleuz80/ha_chatassistant/wiki/Türklingel) | Livebilder und Kamera-Reiter, Einblendung beim Klingeln, Besucherfotos, Türöffner, Schnellantworten und Handy-Benachrichtigungen. |
| [Babyphone](https://github.com/nukleuz80/ha_chatassistant/wiki/Babyphone) | 🧪 Tablet, Handy oder Kamera als Babyphone mit lokaler Weinerkennung, Alarm und Einschlafmusik. Achtet auf Wunsch auch auf Hund, Katze oder Rauchmelder. |
| [Freunde & Raum-Codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen) | Ausgewählte [Messwerte und Melder teilen](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen#entitäten-teilen), auf Wunsch mit Enddatum. Anrufe und Chats zwischen Home-Assistant-Installationen, PIN-geschützte Freundeseinladungen, Raum-Codes mit QR-Einladung und optionaler TURN-Relay. |
| [Festnetz & SIP](https://github.com/nukleuz80/ha_chatassistant/wiki/Festnetz-ueber-die-FRITZBox) | Ein- und ausgehende Anrufe über FRITZ!Box oder einen SIP-Anbieter, Telefonbuchabgleich per FRITZ!Box oder CardDAV, Kontaktauswahl in unterstützten Handy-Browsern, Leitungswahl, Halten und Weitervermitteln. |
| [Messenger-Konten](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) | Telegram, WhatsApp (WAHA), Signal, 🧪 Discord und Matrix. Anhänge, Sprachnachrichten, Suche, Mediengalerie, optionales lokales Archiv, WhatsApp-Verlaufsimport, geplante Nachrichten, Vorlesen und 🧪 Messenger per Sprache über Assist („Schick eine Nachricht an Anna …“, „Was hat Anna geschrieben?“, „Antworte …“; einschaltbar unter Vorlesen; getippt nur für Admins, am Sprachsatelliten für alle im Raum). |
| [Messenger-Unterhaltungen](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) | Antworten, Reaktionen, Bearbeiten, Löschen, Weiterleiten, Lesebestätigungen, Tipp- und Online-Status, @Erwähnungen, Standorte senden und anzeigen, Entwürfe pro Chat, Chatlisten-Filter, Emoji-Auswahl und Sternmarkierungen. Die Verfügbarkeit hängt vom Dienst und Chat ab. |
| [Familie & Kinder](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module#familiengruppe-experimentell) | 🧪 Chats aus verschiedenen Messengern zu einer Familiengruppe verbinden, 🧪 Nachrichten live übersetzen, [Kinder-Messenger](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module#kinder-messenger) mit freigegebenen Kontakten und das [Großeltern-Netz](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen#großeltern-netz-beta) (Beta) für Hilfe- und Rauchmeldungen. |
| [Xplora-Uhr](https://github.com/nukleuz80/ha_chatassistant/wiki/Xplora-Uhr) | Chat mit Medien und Sprachnachrichten, geräteübergreifende Kurztexte im Home-Assistant-Profil, Uhrenfreigaben, Anrufe, Messwerte, Standortverlauf, Uhrensteuerung, Schulzeiten und Erinnerungen. |
| [Untertitel, Protokolle & KI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI) | Live-Untertitel, Transkription von Sprachnachrichten und Festnetzgesprächen, durchsuchbare Gesprächsprotokolle mit Export, KI-Zusammenfassungen und -Auswertung, KI-Antwortvorschläge und Übersetzungen im Direktchat, Brainstorm-Vorschläge und Wochenrückblick. |
| [Anrufbuch, Statistik & Benachrichtigungen](https://github.com/nukleuz80/ha_chatassistant/wiki/Anrufbuch-Statistik-und-Push) | Anrufverlauf, Anruf- und Messenger-Statistik, Push mit Aktionsschaltflächen, Echo-Ansagen, Präsenz, einzelne Kontakte oder Chats stummschalten, Ruhezeiten, Lautlos und Nicht stören. |
| [Automationen](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele) · [Datenschutz und Diagnose](https://github.com/nukleuz80/ha_chatassistant/wiki/Datenschutz-und-DSGVO) | Automationsvorlagen und -aktionen, Ereignisse und Sensoren für eigene Automationen, Speicherdauer, Export eigener Daten und Diagnose-Downloads. |

Linkvorschauen in den Messenger-Chats holt Home Assistant direkt von der verlinkten Seite. Abschalten kannst du das unter **Datenschutz & Speicherdauer → Lokale Linkvorschau abrufen**.

**Funktionswünsche sind ausdrücklich willkommen!** Fehlt dir etwas in ChatAssistant? [Eröffne ein neues Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) und erzähl uns, was dir helfen würde.

**🧪 Experimentell** · Diese Funktionen liefen in Tests, sind aber auf echten Geräten noch nicht breit erprobt. Dazu gehören die Bildschirmfreigabe mit und ohne Ton (auch mit Freunden), die Echo-Lautstärke nach Uhrzeit samt Ausnahmen, passive Stationen und die Erreichbarkeit auf allen HA-Seiten sowie das Discord-Modul.

**Wie läuft es bei dir?** [Berichte in einem neuen Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new), was klappt und wo es hakt. Nenne bitte dein Gerät und den Browser oder die App. Besonders helfen uns Erfahrungen mit experimentellen Funktionen.

## Babyphone (experimentell)

Ein Tablet, Handy oder eine Kamera im Kinderzimmer wird zum Babyphone. Du siehst und hörst auf einem anderen Gerät zu und bekommst einen Alarm, wenn dein Kind weint. Die Erkennung läuft lokal, Tonaufnahmen speichert ChatAssistant nicht. Bildschirmschoner und Einschlafmusik sind dabei.

Die Erkennung kann Weinen überhören oder andere Geräusche verwechseln. Verlasse dich zur Aufsicht nicht allein darauf. [Babyphone einrichten](https://github.com/nukleuz80/ha_chatassistant/wiki/Babyphone)

## Über eine Reolink-Kamera sprechen

Für eine Reolink-Kamera mit Lautsprecher brauchst du die Reolink-Integration von Home Assistant. Öffne in den ChatAssistant-Optionen **Hausfunk & Karte → Kameras**. Ist die Reolink-Kamera schon als Bildquelle gewählt, lass **Sprechen über** leer. Kommt das Bild zum Beispiel von Frigate, wähle dort die passende Reolink-Kamera. Unter **Stimme für getippte Sätze** legst du fest, wessen Sprachausgabe vorliest. Du brauchst Steuerrechte für beide Kameras.

Tippe im Kamera-Reiter auf **Sprechen**, erlaube den Mikrofonzugriff und beende die Übertragung mit **Stoppen**. Mit **Halb-Duplex** bleibt der Kameraton beim Sprechen stumm. Pro Kameralautsprecher kann immer nur eine Person sprechen. Wenn du die Ansicht pausierst, endet die Übertragung.

Unter **Text sprechen lassen** kannst du bis zu 300 Zeichen eingeben und mit **Senden** vorlesen lassen. Dafür braucht Home Assistant FFmpeg und die Sprachausgabe der gewählten Tür-Pipeline oder der Standard-Pipeline. Bei einer Cloud-Stimme erhält der Anbieter den gesendeten Text. Wähle eine lokale Stimme, wenn der Text im Haus bleiben soll.

## Autonomer Türassistent

**🧪 Experimentell** · Diese Funktion ist neu und kann sich noch ändern. Wir freuen uns über [Rückmeldungen auf GitHub](https://github.com/nukleuz80/ha_chatassistant/issues/new).

Beim Klingeln fragt der Assistent, wer da ist, und meldet dir zum Beispiel eine Paketlieferung. **Er öffnet die Tür nie selbst.**

Wähle pro Türklingel **Aus**, **Klassische KI (Station)** oder **Autonom (Klingel)** mit einem Gespräch direkt an der Klingel. Für den autonomen Betrieb brauchst du eine Eufy-Klingel mit Gegensprechen über `eufy-security-ws`, FFmpeg und eine Assist-Pipeline mit Spracherkennung (STT) und Sprachausgabe (TTS). Der Ton wurde an der Eufy T8200 getestet. Der Alltagstest steht noch aus.

[Station einrichten und Gesprächsablauf testen](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomer-Türassistent)

## Familiengruppe

**🧪 Experimentell** · Diese Funktion ist neu und kann sich noch ändern. Wir freuen uns über [Rückmeldungen auf GitHub](https://github.com/nukleuz80/ha_chatassistant/issues/new).

Mit einer Brücke verbindest du zwei bis acht bestehende Chats, auch über verschiedene Messenger hinweg. Richte die Messenger ein und wähle als Administrator in der Karte **Brücke anlegen**. Nachrichten aus einem teilnehmenden Chat werden an die anderen weitergeleitet.

Jeder eingeladene Chat hat sieben Tage Zeit, mit **JA** zuzustimmen oder mit **NEIN** abzulehnen. Erst nach der Zustimmung werden Nachrichten weitergeleitet. Mit **STOPP** kann ein Chat jederzeit aussteigen.

## Live-Übersetzung

**🧪 Experimentell** · Diese Funktion ist neu und kann sich noch ändern. Wir freuen uns über [Rückmeldungen auf GitHub](https://github.com/nukleuz80/ha_chatassistant/issues/new).

Wähle in den Integrationsoptionen unter **🤖 KI & Mitschrift → 📝 Transkription** eine **KI-Aufgabe für Übersetzungen** und die **Haussprache**. Ohne KI-Aufgabe bleibt die Übersetzung aus. Bei einer Cloud-KI erhält der Anbieter die Texte.

Danach übersetzt ChatAssistant fremdsprachige Nachrichten automatisch. Schaltest du das ab, wählst du im Nachrichtenmenü **Übersetzen**. Ist die Automatik an, siehst du auch bei Anrufen die Übersetzung unter den fremdsprachigen Untertiteln der anderen, sobald alle der Mitschrift zugestimmt haben.

## Bildschirmfotos

<img src="images/doc_start_desktop.png" alt="Startansicht mit Stationen und Schaltflächen für Chat, Sprach- und Videoanrufe" width="650">

<img src="images/doc_doorbell_popup_desktop.png" alt="Pop-up beim Klingeln mit Livebild der Haustür und Knopf zum Öffnen der Tür" width="650">

<img src="images/doc_direct_chat_mobile.png" alt="Direktchat mit einer Beispielnachricht und Schaltflächen für Text, Anhänge und Sprachnachrichten" width="300">

<img src="images/doc_screen_share_view_desktop.png" alt="Videoanruf, in dem die Gegenseite ihren Bildschirm mit einem Diagramm teilt" width="650">

## Installieren

Du brauchst Home Assistant ab 2026.11.0. Öffne dein Dashboard über HTTPS, damit du Mikrofon und Kamera nutzen kannst.

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

- **Marketplace.** Nutze den Button oben oder füge `https://github.com/nukleuz80/ha_chatassistant` als benutzerdefiniertes Repository vom Typ **Integration** hinzu. Lade ChatAssistant herunter und starte Home Assistant neu.
- **Manuell.** Lade `chatassistant.zip` aus dem [neuesten stabilen Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) herunter, entpacke den Inhalt nach `/config/custom_components/chatassistant/` und starte Home Assistant neu.

Die [Installationsanleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-und-Einrichtung) erklärt Updates, optionale Apps und das [Entfernen](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-und-Einrichtung#7-chatassistant-entfernen).

## In fünf Minuten loslegen

1. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen**, wähle **ChatAssistant** und bestätige die ersten Dialoge mit **OK**.
2. Wähle unter **Ort** die eigene Seite **ChatAssistant** in der Seitenleiste oder ein Dashboard. Beim Dashboard wählst du anschließend die **Ansicht**. Zum Schluss fragt Home Assistant nach Name und Bereich, das kannst du überspringen.
3. Öffne die Karte auf zwei Geräten über HTTPS. Tippe oben in der Karte auf die Standortmarkierung, um den Gerätenamen zu ändern.
4. Öffne **Chat** und tippe bei der anderen Station auf **Sprachanruf** (Hörer). Auf schmalen Bildschirmen findest du den Knopf unter **⋮ Aktionen**. Wähle am zweiten Gerät **Nur Audio annehmen**. Erlaube auf beiden Geräten den Mikrofonzugriff, wenn der Browser danach fragt.

Optionale Module findest du unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren** (Zahnrad).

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

Fragen stellen und Tipps austauschen kannst du hier:

- **Discord:** [ChatAssistant-Server](https://discord.gg/DEp8PMKRex)
- **Matrix:** [#chatassistant:matrix.org](https://matrix.to/#/#chatassistant:matrix.org)

Beide sind öffentlich. Teile dort keine Zugangsdaten, Telefonnummern oder privaten Nachrichten.

## Mehr im Wiki

[Dashboard-Karte und Bedienung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung) · [Dienste und Ereignisse](https://github.com/nukleuz80/ha_chatassistant/wiki/Dienste-und-Ereignisse) · [Freunde und Raum-Codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen) · [Protokolle und KI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI) · [FAQ und Fehlerbehebung](https://github.com/nukleuz80/ha_chatassistant/wiki/Fehlerbehebung-und-FAQ)

