🏠 [Start](Home) · 🇬🇧 [English version](Quick-Start)

In fünf Schritten von der Installation zum ersten verschlüsselten Videoanruf oder zur Hauskonferenz.

## 1. Installieren & Integration hinzufügen

Installiere ChatAssistant über den Marketplace (siehe [Installation & Einrichtung](Installation-und-Einrichtung)) und starte die Einrichtung über den Button oder über **Einstellungen → Geräte & Dienste → Integration hinzufügen → ChatAssistant**.

[![ChatAssistant einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

## 2. Karte ins Dashboard einfügen

Wähle unter **Ort** die eigene Seite **ChatAssistant** in der Seitenleiste oder ein Dashboard. Beim Dashboard wählst du anschließend die **Ansicht**. Zum Schluss fragt Home Assistant nach Name und Bereich. Das kannst du überspringen.

In einem neuen Home Assistant steht noch kein Dashboard zur Auswahl, weil die automatische Übersicht unverändert bleibt. Nimm dann die Seite in der Seitenleiste.

Für die manuelle Platzierung wähle **Nein, die Karte füge ich selbst ein**. Bearbeite dann dein Dashboard, tippe in einem Abschnitt auf **+** und öffne den Reiter **Nach Karte**. Suche dort nach **ChatAssistant Card**. Für ein YAML-Dashboard verwende:

```yaml
type: custom:chatassistant-card
title: ChatAssistant
layout: detail
```

Für eine schmale Zeile auf dem Hauptdashboard nutze `layout: tile`, für ein Kiosk-Wandtablet `layout: panel`. Optional fügst du `door_entity: lock.haustuer` hinzu, um direkt im Videoanruf die Tür zu öffnen.

## 3. Gerät benennen & Audio prüfen

1. Öffne die Karte auf zwei Geräten über HTTPS, etwa auf einem Tablet und einem Smartphone.
2. Tippe oben in der Karte auf die Standortmarkierung oder wähle **⚙️ Einstellungen → Gerät → Name → Ändern**. Gib einen eindeutigen Namen wie „Tablet im Flur“ ein und bestätige mit dem Häkchen **Name speichern**.
3. Gehe in der Karte zu **⚙️ Einstellungen → Anrufe & Ton**. Tippe bei **Mikrofon & Ton** auf **Öffnen**.
4. Tippe auf **Vorschau** und erlaube den Zugriff auf Mikrofon und Kamera. Wähle Mikrofon, Kamera und, sofern der Browser es unterstützt, Lautsprecher. Prüfe den Pegel und spiele den **Testton** ab.
5. Tippe auf **Mikrofontest starten**. Sprich vier Sekunden lang und höre dir die Aufnahme an. Bei Bedarf kannst du für **Anrufe** und **Festnetz** unterschiedliche Klingeltöne wählen.
6. Tippe ganz unten auf **Einstellungen speichern & Schließen**.

## 4. Ersten Anruf, Direktchat oder Hauskonferenz starten

<div align="center">

| Reiter „Chat“ (Desktop) | Reiter „Chat“ (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_start_desktop.png" alt="Reiter „Chat“ am Desktop: Stationen, Hauskonferenz sowie Chat-, Audio- und Video-Knöpfe pro Kontakt" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_start_mobile.png" alt="Reiter „Chat“ auf dem Handy: kompakte Kontaktzeilen mit Aktionsmenü für Chat und Anruf" width="240"> |
| <sub>Hauskonferenz starten, Rundruf auslösen oder per Klick Direktchat/Anruf wählen</sub> | <sub>Kompakte Handy-Ansicht: über ⋮ Chat, Sprach- oder Videoanruf starten</sub> |

| Direktchat (Desktop) | Direktchat (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_direct_chat_desktop.png" alt="Direktchat am Desktop mit Textfeld, Medienanhang, Emoji und Sprachnachricht" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_direct_chat_mobile.png" alt="Direktchat auf dem Handy mit Eingabezeile und Senden-Knopf" width="240"> |
| <sub>Direktchat ohne Anruf: Text, Foto/Video, Sprachnachricht oder Emoji senden</sub> | <sub>Schmale Handy-Ansicht: Nachrichten lesen, beantworten und Anhänge senden</sub> |

| Eingehender Anruf (Desktop) | Eingehender Anruf (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_incoming_call_desktop.png" alt="Eingehender Videoanruf am Desktop mit Knöpfen zum Annehmen und Ablehnen" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_incoming_call_mobile.png" alt="Eingehender Videoanruf auf dem Handy" width="240"> |
| <sub>Mit Video oder nur mit Ton annehmen, ablehnen oder eine Schnellantwort senden</sub> | <sub>Dieselben Knöpfe untereinander, gut mit dem Daumen erreichbar</sub> |

| Laufender Anruf / Konferenz (Desktop) | Laufender Anruf / Konferenz (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_call_desktop.png" alt="Laufender Anruf am Desktop mit Anrufleiste für Stummschalten, Kamera, Chat, Optionen und Auflegen" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_call_mobile.png" alt="Laufender Anruf auf dem Handy mit erreichbarer Bedienleiste zum Stummschalten, Wechseln der Kamera und Auflegen" width="240"> |
| <sub>Im Gespräch: Stummschalten, Kamera umschalten, Chat öffnen, Geräte wechseln oder auflegen</sub> | <sub>Alle Anrufsteuerungen bleiben auch auf schmalen Bildschirmen vollständig erreichbar</sub> |

</div>

Öffne **Chat**. Auf schmalen Bildschirmen zeigt **⋮ Aktionen** die Knöpfe neben einer Station an.

* **Anruf** – Wähle **Sprachanruf** oder **Videoanruf**. Tippe im Anrufdialog am zweiten Gerät auf **Nur Audio annehmen**. Bei einem Videoanruf kannst du auch **Mit Video annehmen** wählen.
* **Direktchat** – Tippe auf die Sprechblase **Chat mit …**, um ohne Anruf zu schreiben. Die Übertragung ist verschlüsselt. Ab Werk speichert Home Assistant den Verlauf, das [kannst du abschalten](Datenschutz-und-DSGVO).
* **Hauskonferenz** – Tippe auf **Hauskonferenz**. Weitere Stationen treten über denselben Knopf bei.
* **Rundruf** – Sobald mindestens zwei weitere lokale Stationen angezeigt werden, kannst du mit **Rundruf** alle freien Stationen gleichzeitig anklingeln. Stationen mit **Nicht stören** werden übersprungen.

## 5. Nach außen verbinden (optional)

Optionale Module findest du unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**.

| Ziel | Weg | Anleitung |
| :--- | :--- | :--- |
| **Freunde mit Home Assistant** | **Chat → Freunde → Hinzufügen → Einladungscode erstellen**. Wähle unter **Für wen?** die Sichtbarkeit und teile den Einmal-PIN getrennt vom Code oder QR-Code. | [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen#freunde-andere-home-assistants) |
| **Verbindung per Raum-Code** | **⚙️ Einstellungen → Freunde & Remote → Raum-Code → Einrichten**. Erzeuge mit **Neu** einen Code und wähle **Einladung kopieren** und **Speichern & Verbinden**. | [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen#anonymer-raum-code--magic-invite) |
| **FRITZ!Box-Festnetz** | **Telefon (ChatAssistant)** einrichten und starten. Unter **Konfigurieren → 📞 Telefon** die Option **Festnetz verwenden** aktivieren und das Geheimnis eintragen. Danach **Telefon** öffnen. | [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox) |
| **Xplora-Uhr** | HA Xplora Watch verbinden und als Administrator **Xplora** öffnen. Freigaben unter **Konfigurieren → 💬 Messenger → Xplora-Freigaben** verwalten. | [Xplora-Uhr](Xplora-Uhr) |
| **Telegram / WhatsApp / Signal / Matrix / Discord** | Unter **Konfigurieren** den passenden Eintrag unter **💬 Messenger** wählen und das Modul aktivieren. | [Messenger-Module](Messenger-Module) |

## Wie geht es weiter?

* 📱 Alle Bedienelemente & Kartenoptionen: [Dashboard-Karte & Bedienung](Dashboard-Karten-und-Bedienung)
* 🎙️ Live-Untertitel & KI-Zusammenfassungen: [Transkription, Protokolle & KI](Transkription-Protokolle-und-KI)
* 🤖 Türklingel-Automationen bauen: [Automationen & Beispiele](Automationen-und-Beispiele)
