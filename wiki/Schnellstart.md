🏠 [Start](Home) · 🇬🇧 [English version](Quick-Start)

In fünf Schritten von der Installation zum ersten verschlüsselten Videoanruf oder zur Hauskonferenz.

## 1. Installieren & Integration hinzufügen

Installiere ChatAssistant über den Marketplace (siehe [Installation & Einrichtung](Installation-und-Einrichtung)) und richte den Hub ein:

[![ChatAssistant einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

## 2. Karte ins Dashboard einfügen

Dashboard bearbeiten ➔ **Karte hinzufügen** ➔ nach *ChatAssistant* suchen, oder direkt als YAML:

```yaml
type: custom:chatassistant-card
title: ChatAssistant
layout: detail
```

Für eine schmale Zeile auf dem Hauptdashboard nutze `layout: tile`, für ein Kiosk-Wandtablet `layout: panel`. Optional fügst du `door_entity: lock.haustuer` hinzu, um direkt im Videoanruf die Tür zu öffnen.

## 3. Gerät benennen & Audio prüfen

1. Öffne das Dashboard auf zwei Geräten (z. B. Wandtablet und Smartphone über HTTPS).
2. Jedes Gerät vergibt automatisch einen Namen (z. B. `iPhone`, `Windows-PC`). Tippe oben rechts auf das **Stift-Symbol (`✏️`)** neben deinem Gerätenamen, um z. B. `Flur Tablet` zu setzen.
3. Tippe auf **⚙️ Einstellungen → Mikrofon & Ton**:
   * Wähle Mikrofon, Kamera und Lautsprecher aus.
   * Prüfe Pegel, Testton und die **4-Sekunden-Echoprobe**.
   * Wähle bei Bedarf deinen Klingelton für **Anrufe** und **Festnetz**.

## 4. Ersten Anruf oder Hauskonferenz starten

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/ha_start_friends.png" alt="ChatAssistant Startansicht mit Hauskonferenz, Stationen und Freunden" width="760">
</div>

* **1:1-Anruf:** Im Reiter **Start** erscheinen alle verbundenen Stationen mit grünem Statuspunkt. Tippe auf **📹 Video** oder **🎙️ Audio**. Die Gegenseite nimmt mit *Mit Video annehmen* oder *Nur Audio annehmen* an (*Mutual Consent*).
* **Hauskonferenz:** Tippe auf **👥 Hauskonferenz** – weitere Stationen treten mit einem Tipp demselben Video-Grid bei.
* **Rundumruf:** Tippe auf **📢 Alle anrufen**, um alle freien Stationen (außer im *Nicht stören*-Modus) gleichzeitig anzuklingeln.

## 5. Nach außen verbinden (optional)

| Ziel | Weg | Anleitung |
| :--- | :--- | :--- |
| **Freunde mit Home Assistant** | **Freunde → Hinzufügen → Einladungscode erstellen** (`CAF1.…` oder QR-Code) | [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen#freunde-andere-home-assistants) |
| **Freunde ohne Home Assistant** | Anonymen **Raum-Code** vereinbaren und per **📋 Einladung** teilen | [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen#anonymer-raum-code--magic-invite) |
| **FRITZ!Box-Festnetz** | Add-on `addon/telefon` installieren und im Reiter **Telefon** loslegen | [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox) |
| **Telegram / WhatsApp / Signal / Matrix / Discord** | Unter **Konfigurieren** pro Modul einschalten | [Messenger-Module](Messenger-Module) |

## Wie geht es weiter?

* 📱 Alle Bedienelemente & Kartenoptionen: [Dashboard-Karte & Bedienung](Dashboard-Karten-und-Bedienung)
* 🎙️ Live-Untertitel & KI-Zusammenfassungen: [Transkription, Protokolle & KI](Transkription-Protokolle-und-KI)
* 🤖 Türklingel-Automationen bauen: [Automationen & Beispiele](Automationen-und-Beispiele)
