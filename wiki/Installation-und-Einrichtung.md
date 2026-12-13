🏠 [Start](Home) · 🇬🇧 [English version](Installation-and-Setup)

Alle Wege zur Installation von ChatAssistant sowie der optionalen lokalen Add-ons.

## Voraussetzungen

| Komponente | Voraussetzung | Hinweis |
| :--- | :--- | :--- |
| **Home Assistant** | Core `2026.11.0` oder neuer | Getestet mit aktuellem Marketplace |
| **HTTPS / localhost** | Zwingend für Mikrofon & Kamera | Browser blockieren WebRTC-Medienzugriffe auf reinem `http://` (ohne HTTPS funktioniert nur der Zuhören-Modus `recvonly`) |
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

ChatAssistant verwendet genau **einen** zentralen Integrationseintrag (*Single Config Entry*), der automatisch das Gerät **ChatAssistant Hub** anlegt. Alle weiteren Module schaltest du danach unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren** frei (siehe [Einstellungen](Einstellungen)).

## 4. Dashboard-Karte einbinden

Seit **v2.8.1** liefert die Integration die Lovelace-Karte selbst unter `/chatassistant_card/chatassistant-card.js?v=<version>` aus und registriert sie als globales Frontend-Modul. Eine manuelle Dashboard-Ressource ist **nicht** nötig.

**Seit v2.54.0** fragt die Einrichtung am Ende, wo die Karte erscheinen soll: als eigene Seite **ChatAssistant** in der Seitenleiste, oben in einer Ansicht eines Dashboards (Dashboard und Ansicht wählbar) oder gar nicht. Später geht das über **Optionen → 🧩 Karte anzeigen**. Angeboten werden nur Dashboards, die in der Oberfläche bearbeitet werden.

### Upgrade von v2.8.0 oder älter

Falls du früher eine manuelle Ressource angelegt hast:
1. Entferne die Dashboard-Ressource bzw. den `extra_module_url`-Eintrag `/local/chatassistant/chatassistant-card.js`.
2. Starte zuerst mit der aktuellen Integration. Sie verschiebt ältere Schnappschüsse aus `/config/www/chatassistant/history/` nach `/config/chatassistant/snapshots/`. Prüfe, ob die Bilder angekommen sind, bevor du den alten Ordner entfernst.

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

### Ohne App-Store: Apps per Docker auf einem anderen Rechner (seit v2.54.1)

Die Integration erreicht die Apps über Adresse und Port. Sie können deshalb auch auf einem NAS, Mini-PC oder Server laufen, etwa bei **Home Assistant Container/Core** ohne App-Store oder um das HA-Gerät zu entlasten. Im Ordner [`docker/`](https://github.com/nukleuz80/ha_chatassistant/tree/main/docker) liegt eine fertige `docker-compose.yml`:

1. Den Ordner `docker/` auf den Rechner kopieren (oder das Repository klonen).
2. **Telefon:** `telefon/options.example.json` nach `telefon/options.json` kopieren und ausfüllen. Die Felder entsprechen den App-Optionen, `listen_lan` muss `true` sein. Dann `docker compose up -d telefon`. Der Container läuft im Host-Netz und braucht die freien Ports `5038` (AMI), `8188` (WebSocket), `5070/udp` (SIP) und `10000–10200/udp` (Sprache).
3. **Signal:** `docker compose up -d signal`. Port `8080` hat keinen Passwortschutz und darf nur im Heimnetz erreichbar sein.
4. **WhatsApp:** `.env.example` nach `.env` kopieren, `WAHA_API_KEY` setzen (mindestens 16 Zeichen), dann `docker compose up -d waha`. Port `3000`.
5. In den ChatAssistant-Optionen statt der voreingestellten lokalen Adresse bzw. der App-Adresse die **IP dieses Rechners** eintragen: Festnetz (Adresse + Geheimnis), Signal-URL `http://APP-HOST:8080`, WAHA-URL `http://APP-HOST:3000`.

Updates: `docker compose pull && docker compose up -d`; das Telefon baut mit `docker compose build --pull telefon` neu. Auf ARM-Rechnern (Raspberry Pi) beim Telefon `TELEFON_BASE=ghcr.io/home-assistant/aarch64-base:3.22` setzen und bei WAHA das Image `devlikeapro/waha:gows-arm` nehmen.

## 6. Optionale `configuration.yaml`-Freigaben

Für den Versand lokaler Besucher-Schnappschüsse (z. B. über `telegram_bot`) sowie für die Nutzung von `chatassistant.transcribe` mit Dateien außerhalb von `/media`:

```yaml
homeassistant:
  allowlist_external_dirs:
    - /config/chatassistant
```

## 7. ChatAssistant entfernen

Wenn du ChatAssistant vollständig aus Home Assistant entfernen möchtest:

1. **Integration löschen:** Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → ⋮ → Löschen** und bestätige. Damit werden der Integrationseintrag, alle Entitäten und die ggf. eingerichtete Seitenleisten-Ansicht entfernt.
2. **Integrationsdateien entfernen:**
   - **Über den Marketplace (HACS):** Öffne den Marketplace, wähle **ChatAssistant → ⋮ → Entfernen**.
   - **Manuelle Installation:** Lösche den Ordner `/config/custom_components/chatassistant/`.
3. **Optionale Apps / Container entfernen (falls genutzt):** Deinstalliere die optionalen Apps (*Telefon*, *WAHA WhatsApp*, *Signal*) unter **Einstellungen → Apps** bzw. stoppe und entferne die zugehörigen Docker-Container.
4. **Home Assistant neu starten.**
5. **Gespeicherte Daten bereinigen (optional):** Lokale Daten (Einstellungen, Anrufprotokolle, Freunde, Sternmarkierungen, Transkripte und Klingeltöne unter `/config/.storage/chatassistant*` sowie Schnappschüsse/Medien unter `/config/chatassistant/`) bleiben beim Löschen der Integration erhalten und können bei Bedarf manuell gelöscht werden. Falls du `/config/chatassistant` in `configuration.yaml` unter `allowlist_external_dirs` eingetragen hast, entferne diesen Eintrag ebenfalls.

## Wie geht es weiter?

* 🚀 Erste Schritte in 5 Minuten: [Schnellstart](Schnellstart)
* 🌐 Fernzugang über Nabu Casa, Cloudflare oder Tailscale: [Tailscale-Zugang in 5 Schritten](Freunde-und-Remote-Verbindungen#tailscale-zugang-in-5-schritten)
* 🎛️ Alle Options-Schritte im Detail: [Einstellungen](Einstellungen)
