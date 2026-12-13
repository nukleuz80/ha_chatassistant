🏠 [Start](Home) · 🇬🇧 [English version](Quick-Start)

In fünf Schritten von der Installation zum ersten verschlüsselten Videoanruf oder zur Hauskonferenz.

## 1. Installieren & Integration hinzufügen

Installiere ChatAssistant über den Marketplace (siehe [Installation & Einrichtung](Installation-und-Einrichtung)) und richte den Hub ein:

[![ChatAssistant einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

## 2. Karte ins Dashboard einfügen

Wähle am Ende der Einrichtung die eigene Seite **ChatAssistant** in der Seitenleiste oder eine Dashboard-Ansicht. Wenn du die Karte später manuell einfügst, bearbeite das Dashboard, wähle **Karte hinzufügen** und suche nach **ChatAssistant**. Für ein YAML-Dashboard verwende:

```yaml
type: custom:chatassistant-card
title: ChatAssistant
layout: detail
```

Für eine schmale Zeile auf dem Hauptdashboard nutze `layout: tile`, für ein Kiosk-Wandtablet `layout: panel`. Optional fügst du `door_entity: lock.haustuer` hinzu, um direkt im Videoanruf die Tür zu öffnen.

## 3. Gerät benennen & Audio prüfen

1. Öffne das Dashboard auf zwei Geräten (z. B. Wandtablet und Smartphone über HTTPS).
2. Jedes Gerät vergibt automatisch einen Namen (z. B. `iPhone`, `Windows-PC`). Tippe oben rechts auf das **Stift-Symbol (`✏️`)** neben deinem Gerätenamen, um z. B. `Flur Tablet` zu setzen.
3. Tippe auf **⚙️ Einstellungen → Anrufe & Ton → Mikrofon & Ton**:
   * Wähle Mikrofon, Kamera und Lautsprecher aus.
   * Prüfe Pegel, Testton und die **4-Sekunden-Echoprobe**.
   * Wähle bei Bedarf deinen Klingelton für **Anrufe** und **Festnetz**.

## 4. Ersten Anruf, Direktchat oder Hauskonferenz starten

<div align="center">

| Startansicht (Desktop) | Startansicht (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_start_desktop.png" alt="Startansicht am Desktop: Stationen, Hauskonferenz sowie Chat-, Audio- und Video-Knöpfe pro Kontakt" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_start_mobile.png" alt="Startansicht auf dem Handy: kompakte Kontaktzeilen mit Aktionsmenü für Chat und Anruf" width="240"> |
| <sub>Hauskonferenz starten, Rundruf auslösen oder per Klick Direktchat/Anruf wählen</sub> | <sub>Kompakte Handy-Ansicht: über ⋮ Chat, Sprach- oder Videoanruf starten</sub> |

| E2EE-Direktchat (Desktop) | E2EE-Direktchat (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_direct_chat_desktop.png" alt="Ende-zu-Ende-verschlüsselter Direktchat am Desktop mit Textfeld, Medienanhang, Emoji und Sprachnachricht" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_direct_chat_mobile.png" alt="Ende-zu-Ende-verschlüsselter Direktchat auf dem Handy mit Eingabezeile und Senden-Knopf" width="240"> |
| <sub>Direktchat ohne Anruf: Text, Foto/Video, Sprachnachricht oder Emoji direkt verschlüsselt senden</sub> | <sub>Schmale Handy-Ansicht: Nachrichten lesen, beantworten und Anhänge senden</sub> |

| Laufender Anruf / Konferenz (Desktop) | Laufender Anruf / Konferenz (Handy) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_call_desktop.png" alt="Laufender Anruf am Desktop mit Anrufleiste für Stummschalten, Kamera, Chat, Optionen und Auflegen" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_call_mobile.png" alt="Laufender Anruf auf dem Handy mit erreichbarer Bedienleiste zum Stummschalten, Wechseln der Kamera und Auflegen" width="240"> |
| <sub>Im Gespräch: Stummschalten, Kamera umschalten, Chat öffnen, Geräte wechseln oder auflegen</sub> | <sub>Alle Anrufsteuerungen bleiben auch auf schmalen Bildschirmen vollständig erreichbar</sub> |

</div>

* **1:1-Anruf:** Im Reiter **Start** erscheinen alle verbundenen Stationen mit grünem Statuspunkt. Tippe auf **📹 Video** oder **🎙️ Audio**. Die Gegenseite nimmt mit *Mit Video annehmen* oder *Nur Audio annehmen* an (*Mutual Consent*).
* **Direktchat ohne Anruf:** Tippe auf das **💬 Chat-Symbol** neben einem Kontakt, um ohne Kamera-/Mikrofonzugriff verschlüsselt zu schreiben oder Medien zu teilen.
* **Hauskonferenz:** Tippe auf **👥 Hauskonferenz** – weitere Stationen treten mit einem Tipp demselben Video-Grid bei.
* **Rundumruf:** Tippe auf **📢 Alle anrufen**, um alle freien Stationen (außer im *Nicht stören*-Modus) gleichzeitig anzuklingeln.

## 5. Nach außen verbinden (optional)

| Ziel | Weg | Anleitung |
| :--- | :--- | :--- |
| **Freunde mit Home Assistant** | **Freunde → Hinzufügen → Einladungscode erstellen** (`CAF2.…` oder QR-Code, jeweils mit separatem PIN) | [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen#freunde-andere-home-assistants) |
| **Verbindung per Raum-Code** | Anonymen **Raum-Code** vereinbaren und per **📋 Einladung** teilen | [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen#anonymer-raum-code--magic-invite) |
| **FRITZ!Box-Festnetz** | Add-on `addon/telefon` installieren und im Reiter **Telefon** loslegen | [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox) |
| **Xplora-Uhr** | HA Xplora Watch verbinden und **Xplora** öffnen | [Xplora-Uhr](Xplora-Uhr) |
| **Telegram / WhatsApp / Signal / Matrix / Discord** | Unter **Konfigurieren** pro Modul einschalten | [Messenger-Module](Messenger-Module) |

## Wie geht es weiter?

* 📱 Alle Bedienelemente & Kartenoptionen: [Dashboard-Karte & Bedienung](Dashboard-Karten-und-Bedienung)
* 🎙️ Live-Untertitel & KI-Zusammenfassungen: [Transkription, Protokolle & KI](Transkription-Protokolle-und-KI)
* 🤖 Türklingel-Automationen bauen: [Automationen & Beispiele](Automationen-und-Beispiele)
