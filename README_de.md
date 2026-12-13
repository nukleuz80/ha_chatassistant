<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Integration hinzufügen](https://img.shields.io/badge/Home%20Assistant-Integration%20hinzuf%C3%BCgen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/badge/Release-v2.74.2-blue.svg?style=flat-square)](CHANGELOG_de.md)
[![Datenschutz](https://img.shields.io/badge/DSGVO-Datenschutzrichtlinie-green.svg?style=flat-square)](PRIVACY_de.md)
[![Wiki](https://img.shields.io/badge/Doku-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)
![Vibe Coded](https://img.shields.io/badge/Entwickelt%20mit-Vibe%20Coding-ff69b4?style=flat-square)

</div>

## Was ist ChatAssistant?

ChatAssistant macht aus deinen Home-Assistant-Dashboards eine Video- und Sprach-Gegensprechanlage. In derselben Karte kannst du mit anderen Stationen chatten, nachsehen, wer geklingelt hat, und bei Bedarf Messenger oder dein Festnetz anbinden. Starte mit zwei Geräten im Heimnetz und ergänze die Funktionen, die du brauchst.

## Highlights

<img src="images/doc_start_desktop.png" alt="Startansicht mit Stationen und Schaltflächen für Chat, Sprach- und Videoanrufe" width="650">

- **Von Raum zu Raum sprechen.** Ruf eine Station oder alle erreichbaren Stationen an oder triff dich mit mehreren Leuten in der Hauskonferenz. Chatten geht auch ohne Anruf. [Gegensprechanlage und Hauskonferenz](https://github.com/nukleuz80/ha_chatassistant/wiki/Lokale-Gegensprechanlage-und-Hauskonferenz)
- **Sehen, wer vor der Tür steht.** Öffne einen Kamera-Reiter oder lass beim Klingeln die Liveansicht anzeigen. [Türklingel-Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Türklingel)
- **Unterhaltungen an einem Ort.** Binde Telegram, WhatsApp, Signal, Matrix oder Discord an, chatte mit einer Xplora-Uhr oder telefoniere über das Festnetz deiner FRITZ!Box. [Messenger-Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) · [Festnetz-Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Festnetz-ueber-die-FRITZBox)

<img src="images/doc_direct_chat_mobile.png" alt="Direktchat mit einer Beispielnachricht und Schaltflächen für Text, Anhänge und Sprachnachrichten" width="300">

## Installieren

Du brauchst Home Assistant ab 2026.11.0. Öffne dein Dashboard über HTTPS, damit du Mikrofon und Kamera nutzen kannst.

- **Marketplace.** Nutze den Button oben oder füge `https://github.com/nukleuz80/ha_chatassistant` als benutzerdefiniertes Repository vom Typ **Integration** hinzu. Lade ChatAssistant herunter und starte Home Assistant neu.
- **Manuell.** Lade `chatassistant.zip` aus dem [neuesten stabilen Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) herunter, entpacke den Inhalt nach `/config/custom_components/chatassistant/` und starte Home Assistant neu.

Die [Installationsanleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-und-Einrichtung) erklärt Updates und optionale Apps.

## In fünf Minuten loslegen

1. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen** und wähle **ChatAssistant**.
2. Wähle eine eigene Seite in der Seitenleiste oder füge die Karte in eine vorhandene Dashboard-Ansicht ein.
3. Öffne die Karte auf zwei Geräten. Gib jeder Station einen Namen und erlaube den Mikrofonzugriff, wenn dein Browser danach fragt.
4. Wähle unter **Start** die andere Station, starte einen Sprachanruf und nimm ihn am zweiten Gerät an. Über die Chat-Schaltfläche kannst du zuerst eine Nachricht schicken.

Im [Schnellstart](https://github.com/nukleuz80/ha_chatassistant/wiki/Schnellstart) findest du Bilder und Hinweise zum Audiotest.

## Was verlässt das Haus?

Ton und Bild zwischen lokalen Stationen laufen normalerweise direkt zwischen deinen Geräten über verschlüsseltes WebRTC. Mit den Standardeinstellungen kann WebRTC Cloudflare STUN kontaktieren, um deine öffentliche IP-Adresse zu ermitteln. Unter **Datenschutz & Speicherdauer → Lokal / eigener TURN** kannst du die eingebauten öffentlichen STUN-Server abschalten. Wenn du Freunde, Raum-Codes, Messenger, Xplora oder Cloud-Dienste für Sprache, KI, Push oder Echo-Ansagen verwendest, gehen die jeweiligen Verbindungsdaten oder Inhalte an den anderen Haushalt oder Anbieter. [Datenschutz im Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki/Datenschutz-und-DSGVO)

## Mehr im Wiki

[Dashboard-Karte und Bedienung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung) · [Freunde und Raum-Codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen) · [Protokolle und KI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI) · [FAQ und Fehlerbehebung](https://github.com/nukleuz80/ha_chatassistant/wiki/Fehlerbehebung-und-FAQ)
