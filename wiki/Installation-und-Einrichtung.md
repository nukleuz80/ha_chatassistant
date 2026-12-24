🏠 [Start](Home) · 🇬🇧 [English version](Installation-and-Setup)

Alle Wege zur Installation von ChatAssistant sowie der optionalen lokalen Add-ons.

## Voraussetzungen

| Komponente | Voraussetzung | Hinweis |
| :--- | :--- | :--- |
| **Home Assistant** | Core `2026.11.0` oder neuer | Für die manuelle Installation ist kein Marketplace nötig. |
| **HTTPS / localhost** | Für Mikrofon und Kamera erforderlich | Über ungesichertes HTTP im Heimnetz kannst du im Anruf nur zuhören und zusehen. |
| **ffmpeg** *(optional)* | Standardmäßig in HA OS enthalten | Nötig für Sprachnachrichten in den Messenger-Modulen |
| **Alexa Media Player** *(optional)* | Für Echo-Durchsagen | Siehe [Anrufbuch, Statistik & Push](Anrufbuch-Statistik-und-Push) |

## 1. Installation über den Marketplace (empfohlen)

[![ChatAssistant im Marketplace öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Klicke auf das Badge oben oder öffne in Home Assistant **Marketplace → ⋮ (oben rechts) → Benutzerdefinierte Repositories**.
2. Trage `https://github.com/nukleuz80/ha_chatassistant` als Typ **Integration** ein.
3. Suche nach **ChatAssistant**, klicke auf **Herunterladen** (`chatassistant.zip` wird automatisch geladen) und starte Home Assistant neu.

**Updates.** Der Marketplace bietet standardmäßig stabile Versionen an. Für eine Vorabversion wähle **⋮ → Neu herunterladen → Beta-Versionen anzeigen**, wähle das Release und starte Home Assistant neu. Updates enthalten frühere Änderungen. Siehe [FAQ](Fehlerbehebung-und-FAQ#warum-bietet-der-marketplace-eine-ältere-version-an).

## 2. Manuelle Installation

1. Lade `chatassistant.zip` aus dem [neuesten Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) herunter.
2. Entpacke das Archiv vollständig nach `/config/custom_components/chatassistant/`.
3. Starte Home Assistant neu.

> [!NOTE]
> Die Python-Abhängigkeiten (`fritzconnection>=1.13.0`, `segno==1.6.6`, `telethon==1.46.0`) installiert Home Assistant beim ersten Laden automatisch.

## 3. Integration einrichten

[![ChatAssistant einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

Nutze den Button oder öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen → ChatAssistant**. Bestätige die ersten Dialoge ohne weitere Eingaben mit **OK**. Danach wählst du den Ort für die Karte. Name und Bereich am Ende kannst du überspringen.

ChatAssistant legt einmalig einen Integrationseintrag und das Gerät **ChatAssistant Hub** an. Optionale Module richtest du anschließend unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren** (Zahnrad) ein (siehe [Einstellungen](Einstellungen)).

## 4. Dashboard-Karte einbinden

Die Integration liefert die Lovelace-Karte selbst unter `/chatassistant_card/chatassistant-card.js?v=<version>` aus und registriert sie als globales Frontend-Modul. Eine manuelle Dashboard-Ressource ist **nicht** nötig.

Im Dialog **ChatAssistant-Karte anzeigen** wählst du unter **Ort** eine der folgenden Möglichkeiten.

- **🧭 Eigene Seite „ChatAssistant“ in der Seitenleiste** ist vorausgewählt.
- **📋 Dashboard** – Wähle den Namen eines Dashboards und im nächsten Schritt **Ansicht wählen** die gewünschte **Ansicht**. Die Karte erscheint oben, bei Abschnittsansichten in einem eigenen Abschnitt. Nur in der Oberfläche bearbeitete Dashboards stehen zur Auswahl. YAML-Dashboards und die automatische Übersicht bleiben unverändert. In einem neuen Home Assistant fehlt diese Auswahl deshalb zunächst.
- **Nein, die Karte füge ich selbst ein** überspringt die Platzierung. Die [Anleitung zum manuellen Einfügen](Schnellstart#2-karte-ins-dashboard-einfügen) enthält auch ein YAML-Beispiel.

Später kannst du unter **Konfigurieren → 🏠 Hausfunk & Karte → 🧩 Karte anzeigen (Seite in der Seitenleiste oder Dashboard)** die Seite in der Seitenleiste hinzufügen oder entfernen und die Karte in weitere Ansichten einfügen. Entferne Karten aus Dashboard-Ansichten direkt im Dashboard-Editor.

### Alte manuelle Karten-Ressource entfernen

Falls du früher eine manuelle Ressource angelegt hast:
1. Entferne die Dashboard-Ressource bzw. den `extra_module_url`-Eintrag `/local/chatassistant/chatassistant-card.js`.
2. Starte zuerst mit der aktuellen Integration. Sie verschiebt ältere Schnappschüsse aus `/config/www/chatassistant/history/` nach `/config/chatassistant/snapshots/`. Prüfe, ob die Bilder angekommen sind, bevor du den alten Ordner entfernst.

## 5. Optionale Apps über das App-Repository installieren

Vier optionale Funktionen nutzen Home-Assistant-Apps direkt aus diesem Repository:

| App | Ordner | Zweck | Anleitung |
| :--- | :--- | :--- | :--- |
| **Telefon (ChatAssistant)** | `addon/telefon` | FRITZ!Box & SIP-Festnetz | [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox) |
| **WAHA WhatsApp (ChatAssistant)** | `addon/waha` | WhatsApp-Modul als gekoppeltes Gerät | [Messenger-Module](Messenger-Module#whatsapp-einrichten) |
| **Signal (ChatAssistant)** | `addon/signal` | Signal-Modul (`signal-cli-rest-api`) | [Messenger-Module](Messenger-Module#signal-einrichten) |
| **Babyphone (ChatAssistant)** | `addon/babyphone` | Weinen im Ton einer Kamera erkennen | [Babyphone](Babyphone#ohne-tablet-die-babyphone-app) |

**Installation per App-Repository (empfohlen):**

[![App-Repository hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)

Oder manuell in Home Assistant unter **Einstellungen → Apps → App-Store → ⋮ → Repositories** die URL `https://github.com/nukleuz80/ha_chatassistant` hinzufügen und anschließend die gewünschte App installieren.

Setze vor dem Start in den App-Optionen für Telefon `secret` und für WAHA `api_key` (jeweils mindestens 16 Zeichen). Verwende denselben Wert in den Einstellungen des jeweiligen Moduls. Bei Signal und WAHA ist die Portfreigabe zum Heimnetz standardmäßig aus.

### Ohne App-Store: Apps per Docker auf einem anderen Rechner

Die Integration erreicht die Apps über Adresse und Port. Sie können deshalb auch auf einem NAS, Mini-PC oder Server laufen, etwa bei **Home Assistant Container/Core** ohne App-Store oder um das HA-Gerät zu entlasten. Im Ordner [`docker/`](https://github.com/nukleuz80/ha_chatassistant/tree/main/docker) liegt eine fertige `docker-compose.yml`:

1. Kopiere den Ordner `docker/` einschließlich `.env.example` auf den Rechner und wechsle in diesen Ordner. Starte nur die benötigten Dienste. Beschränke den Zugriff auf die Ports auf dein vertrauenswürdiges Netz.
2. **Telefon (ChatAssistant)** – Kopiere `telefon/options.example.json` nach `telefon/options.json`. Trage deine SIP-Daten und ein `secret` mit mindestens 16 Zeichen ein. Für einen separaten Rechner muss `listen_lan` auf `true` stehen. Auf ARM64 setze vor dem ersten Start `export TELEFON_BASE=ghcr.io/home-assistant/aarch64-base:3.22`. Starte mit `docker compose up -d telefon`. Der Container nutzt das Host-Netz und braucht freie Ports für AMI (`5038/tcp`), WebSocket (`8188/tcp`), SIP (`5070/udp` und `5070/tcp`) und RTP (`10000–10200/udp`). Die Option `sip_port` legt den SIP-Port der Gegenstelle fest (Standard `5060`).
3. **Signal (ChatAssistant)** – Starte `docker compose up -d signal`. Die API auf Port `8080` hat keinen Passwortschutz.
4. **WAHA WhatsApp (ChatAssistant)** – Kopiere `.env.example` nach `.env` und setze `WAHA_API_KEY` (mindestens 16 Zeichen). Auf ARM64 ersetze in `docker-compose.yml` das Image `devlikeapro/waha:gows` durch `devlikeapro/waha:gows-arm`. Starte `docker compose up -d waha` (Port `3000`).

Unter **Konfigurieren** wählst du das jeweilige Modul. Ersetze `APP-HOST` durch die Adresse des Docker-Rechners.

| Modul | Felder |
| :--- | :--- |
| **📞 Telefon** | **Festnetz verwenden** aktivieren, **Adresse der App** auf `APP-HOST` setzen und `secret` unter **Geheimnis (wie in der App)** eintragen. |
| **💬 Messenger → Signal** | **Signal-Modul aktiv** einschalten und **Adresse der Signal-App** auf `http://APP-HOST:8080` setzen. |
| **💬 Messenger → WhatsApp** | **WhatsApp-Modul aktiv** einschalten, **Adresse der WAHA-App** auf `http://APP-HOST:3000` setzen und `WAHA_API_KEY` unter **API-Key der WAHA-App** eintragen. |

**Images und Updates** – Signal verwendet in beiden Varianten `bbernhard/signal-cli-rest-api:0.102`. Die WAHA-App verwendet für AMD64 `devlikeapro/waha:gows-2026.11.1` und für ARM64 `devlikeapro/waha:gows-arm-2026.11.1`. Die Compose-Datei nutzt die oben genannten Tags ohne Versionsnummer. Aktualisiere einzelne Dienste mit `docker compose pull signal && docker compose up -d signal` (für WhatsApp jeweils `waha` einsetzen). Für Telefon nutze `docker compose build --pull telefon && docker compose up -d telefon` mit derselben Basis wie beim ersten Start.

## 6. Optionale `configuration.yaml`-Freigaben

Für den Versand lokaler Besucher-Schnappschüsse (z. B. über `telegram_bot`) sowie für die Nutzung von `chatassistant.transcribe` mit Dateien außerhalb von `/media`:

```yaml
homeassistant:
  allowlist_external_dirs:
    - /config/chatassistant
```

## 7. ChatAssistant entfernen

Wenn du ChatAssistant vollständig aus Home Assistant entfernen möchtest:

1. **Integration löschen:** Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → ⋮ → Löschen** und bestätige. Damit werden der Integrationseintrag, alle Entitäten und die ggf. eingerichtete Seitenleisten-Ansicht entfernt. Entferne manuell oder über die Einrichtung eingefügte Dashboard-Karten im Dashboard-Editor.
2. **Integrationsdateien entfernen:**
   - **Über den Marketplace:** Öffne den Marketplace, wähle **ChatAssistant → ⋮ → Entfernen**.
   - **Manuelle Installation:** Lösche den Ordner `/config/custom_components/chatassistant/`.
3. **Optionale Apps / Container entfernen (falls genutzt):** Deinstalliere die optionalen Apps (*Telefon*, *WAHA WhatsApp*, *Signal*, *Babyphone*) unter **Einstellungen → Apps** bzw. stoppe und entferne die zugehörigen Docker-Container.
4. **Home Assistant neu starten.**
5. **Gespeicherte Daten bereinigen (optional):** Lokale Daten (Einstellungen, Anrufprotokolle, Freunde, Sternmarkierungen, Transkripte und Klingeltöne unter `/config/.storage/chatassistant*` sowie Schnappschüsse/Medien unter `/config/chatassistant/`) bleiben beim Löschen der Integration erhalten und können bei Bedarf manuell gelöscht werden. Eigene Bilder und Musik fürs Babyphone liegen in den Medien von Home Assistant unter `babyphone/pictures` und `babyphone/music`. Falls du `/config/chatassistant` in `configuration.yaml` unter `allowlist_external_dirs` eingetragen hast, entferne diesen Eintrag ebenfalls.

## Wie geht es weiter?

* 🚀 Erste Schritte in 5 Minuten: [Schnellstart](Schnellstart)
* 🌐 Fernzugang über Nabu Casa, Cloudflare oder Tailscale: [Tailscale-Zugang in 5 Schritten](Freunde-und-Remote-Verbindungen#tailscale-zugang-in-5-schritten)
* 🎛️ Alle Options-Schritte im Detail: [Einstellungen](Einstellungen)
