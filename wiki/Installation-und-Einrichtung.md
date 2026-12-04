🏠 [Start](Home) · 🇬🇧 [English version](Installation-and-Setup)

Alle Wege zur Installation von ChatAssistant sowie der optionalen lokalen Add-ons.

## Voraussetzungen

| Komponente | Voraussetzung | Hinweis |
| :--- | :--- | :--- |
| **Home Assistant** | Core `2026.11.0` oder neuer | Getestet mit aktuellem Marketplace (HACS) |
| **HTTPS / localhost** | Zwingend für Mikrofon & Kamera | Browser blockieren WebRTC-Medienzugriffe auf reinem `http://` (ohne HTTPS funktioniert nur der Zuhören-Modus `recvonly`) |
| **ffmpeg** *(optional)* | Standardmäßig in HA OS enthalten | Nötig für Sprachnachrichten in den Messenger-Modulen |
| **Alexa Media Player** *(optional)* | Für Echo-Durchsagen | Siehe [Anrufbuch, Statistik & Push](Anrufbuch-Statistik-und-Push) |

## 1. Installation über den Marketplace / HACS (empfohlen)

[![ChatAssistant im Marketplace öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Klicke auf das Badge oben oder öffne in Home Assistant **Marketplace → ⋮ (oben rechts) → Benutzerdefinierte Repositories**.
2. Trage `https://github.com/nukleuz80/ha_chatassistant` als Typ **Integration** ein.
3. Suche nach **ChatAssistant**, klicke auf **Herunterladen** (`chatassistant.zip` wird automatisch geladen) und starte Home Assistant neu.

## 2. Manuelle Installation

1. Lade `chatassistant.zip` aus dem [neuesten Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) herunter.
2. Entpacke das Archiv vollständig nach `/config/custom_components/chatassistant/`.
3. Starte Home Assistant neu.

> [!NOTE]
> Die Python-Abhängigkeiten (`fritzconnection>=1.13.0`, `segno==1.6.6`, `telethon==1.46.0`) installiert Home Assistant beim ersten Laden automatisch.

## 3. Integration einrichten

[![ChatAssistant einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

ChatAssistant verwendet genau **einen** zentralen Integrationseintrag (*Single Config Entry*), der automatisch das Gerät **ChatAssistant Hub** anlegt. Alle weiteren Module schaltest du danach unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren** frei (siehe [Einstellungen](Einstellungen)).

## 4. Dashboard-Karte einbinden

Seit **v2.8.1** liefert die Integration die Lovelace-Karte selbst unter `/chatassistant_card/chatassistant-card.js?v=<version>` aus und registriert sie als globales Frontend-Modul. Eine manuelle Dashboard-Ressource ist **nicht** nötig.

### Upgrade von v2.8.0 oder älter

Falls du früher eine manuelle Ressource angelegt hast:
1. Entferne die Dashboard-Ressource bzw. den `extra_module_url`-Eintrag `/local/chatassistant/chatassistant-card.js`.
2. Lösche den Ordner `/config/www/chatassistant/` (falls dort noch ältere Schnappschüsse unter `history/` liegen, verschiebt ChatAssistant sie beim Start automatisch nach `/config/chatassistant/snapshots/`).

## 5. Optionale Apps über das App-Repository installieren

Drei optionale Funktionen nutzen Home-Assistant-Apps direkt aus diesem Repository:

| App | Ordner | Zweck | Anleitung |
| :--- | :--- | :--- | :--- |
| **Telefon (ChatAssistant)** | `addon/telefon` | FRITZ!Box & SIP-Festnetz | [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox) |
| **WAHA WhatsApp (ChatAssistant)** | `addon/waha` | WhatsApp-Modul als gekoppeltes Gerät | [Messenger-Module](Messenger-Module#whatsapp-einrichten) |
| **Signal (ChatAssistant)** | `addon/signal` | Signal-Modul (`signal-cli-rest-api`) | [Messenger-Module](Messenger-Module#signal-einrichten) |

**Installation per App-Repository (empfohlen, seit v2.41.0):**

[![App-Repository hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)

Oder manuell in Home Assistant unter **Einstellungen → Apps → App-Store → ⋮ → Repositories** die URL `https://github.com/nukleuz80/ha_chatassistant` hinzufügen und anschließend die gewünschte App installieren.

## 6. Optionale `configuration.yaml`-Freigaben

Für den Versand lokaler Besucher-Schnappschüsse (z. B. über `telegram_bot`) sowie für die Nutzung von `chatassistant.transcribe` mit Dateien außerhalb von `/media`:

```yaml
homeassistant:
  allowlist_external_dirs:
    - /config/chatassistant
```

## Wie geht es weiter?

* 🚀 Erste Schritte in 5 Minuten: [Schnellstart](Schnellstart)
* 🌐 Fernzugang über Nabu Casa, Cloudflare oder Tailscale: [Tailscale-Zugang in 5 Schritten](Freunde-und-Remote-Verbindungen#tailscale-zugang-in-5-schritten)
* 🎛️ Alle Options-Schritte im Detail: [Einstellungen](Einstellungen)
