🏠 [Start](Home) · 🇬🇧 [English version](Local-Intercom-and-House-Conference)

Lokale 1:1-Gespräche, Rundrufe, WebRTC Full-Mesh-Hauskonferenzen, Türöffner und Besucher-Schnappschüsse.

## 1:1-Anruf & Beidseitige Zustimmung (*Mutual Consent*)

1. Alle geöffneten Dashboards melden sich automatisch per WebSocket bei Home Assistant an und erscheinen im Reiter **Start** als Stationen.
2. Tippe bei einer Station auf **📹 Video** oder **🎙️ Audio** (oder auf **📢 Alle anrufen** für einen Rundruf – *First-to-answer*-Prinzip).
3. Auf der angerufenen Station klingelt es bis zu **45 Sekunden** (`CALL_RING_TIMEOUT`). Kamera und Mikrofon werden **erst nach Klick** auf *Mit Video annehmen* oder *Nur Audio annehmen* freigegeben.

> [!NOTE]
> Über **HTTP** (ohne HTTPS) ist ein Kamerazugriff im Browser blockiert. ChatAssistant fällt dann automatisch in den Zuhören-Modus (`recvonly`), damit du zumindest zuhören kannst. Für volle Gegensprechfunktion immer **HTTPS** oder `localhost` nutzen.

## Mehrteilnehmer-Hauskonferenz (WebRTC Full-Mesh)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/screenshot_conference_grid.svg" alt="ChatAssistant Hauskonferenz Multi-Video-Grid" width="760">
</div>

Seit **v2.0** verbinden sich 2 bis 6+ Stationen im Haus direkt untereinander als **WebRTC Full-Mesh** (Ende-zu-Ende verschlüsselt mit DTLS-SRTP), ohne dass ein externer SFU- oder Media-Server nötig ist:

| Teilnehmer | Grid-Layout |
| :--- | :--- |
| **1** | Großes Einzelbild |
| **2** | 1×2 Zweispalten-Ansicht (auf schmalen Handys gestapelt) |
| **3–4** | 2×2 Kachel-Grid |
| **5–6** | 3×2 Breitwand-Grid |

* Jede Kachel zeigt den Stationsnamen, aktiven Sprecher-Indikator und ggf. das Stumm-Symbol (`🔇`).
* In-Call-Chat und Live-Untertitel werden an alle Teilnehmer der Konferenz verteilt.
* Ein Klick auf **✕ Konferenz verlassen** trennt nur die eigene Station; die übrigen Teilnehmer sprechen unterbrechungsfrei weiter.

### Freunde als Gäste in der Hauskonferenz (seit v2.17.0)

In einer laufenden Konferenz kannst du über **`⋯ → 👤+ Freund einladen`** bis zu **3 Freunde** (andere Home Assistants) als Gäste hinzuholen:
* Beide Home Assistants vermitteln nur das Signaling; Audio/Video fließt weiter direkt per WebRTC zwischen den Geräten.
* Seit **v2.18.0** sehen Gäste auch den Konferenz-Chat (Text und Fotos) und Live-Untertitel; ihre Sätze landen im Protokoll und jeder Gast erhält ein eigenes Protokoll *„Konferenz bei …“*.
* Videos und Sprachnachrichten bleiben aus Bandbreiten-/Datenschutzgründen im Haus (Gäste sehen stattdessen einen Hinweis).
* Persönliche Freunde darf nur deren Besitzer einladen.

## Türöffner & Schnellantworten (`door_entity`)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/screenshot_door_call.svg" alt="Aktiver Tür-Videoanruf mit Türöffner und Schnellaktionen" width="760">
</div>

Hinterlegst du in der Kartenkonfiguration `door_entity`, erscheint in der Anrufleiste der Button **🔓**:

| Entitätstyp | Ausgeführte Aktion |
| :--- | :--- |
| `lock.*` | `lock.unlock` |
| `button.*` | `button.press` |
| `switch.*` | `switch.turn_on` |

Ein Erfolgs-Toast (`🔓 Haustür entriegelt! ✓`) bestätigt die Auslösung. Zusätzlich stehen vordefinierte 1-Klick-Schnellantworten (`📦 Paket ablegen`, `⏳ Komme gleich`, `🚫 Später`) im Gesprächschat bereit.

## Besucher-Schnappschüsse & DSGVO-Archiv

* **Automatisch & manuell:** Bei Annahme eines Videoanrufs speichert ChatAssistant automatisch ein Standbild; während des Gesprächs steht zusätzlich **`⋯ → 📸`** bereit.
* **Geschützter Speicherort:** Bilder liegen unter `/config/chatassistant/snapshots/` (nicht öffentlich in `/config/www/`!) und werden ausschließlich angemeldeten Home-Assistant-Nutzern über `/api/chatassistant/snapshot/<dateiname>` ausgeliefert.
* **Auto-Pruning:** Maximal **50 Schnappschüsse** (max. 5 MB pro Bild); ältere Bilder werden automatisch entfernt.
* **Lightbox im Reiter „Anrufe“:** Klick auf ein Vorschaubild öffnet Zoom, Download (`⬇️ Speichern`) und sofortige DSGVO-Löschung (`🗑️ Löschen`).

## Medien im Anruf-Chat (seit v2.12.0)

Während jedes Gesprächs (lokal, Konferenz, Partner/Freund, Raum-Code) lassen sich im Chat-Drawer **Fotos**, **Videos** und **Sprachnachrichten (max. 3 Minuten)** per `📎`, `📷` (Schnappschuss vom eigenen Bild) oder `🎤` senden:

| Verbindungsart | Maximale Dateigröße | Speicherort / Löschung |
| :--- | :--- | :--- |
| **Eigenes Home Assistant** | **20 MB** | `/config/chatassistant/call_media/`, automatische Löschung nach **24 Stunden** |
| **Partner / Freund (HA)** | **8 MB** | Inline-Übertragung über die gesicherte Verbindung |
| **Anonymer Raum-Code** | **1,5 MB** | P2P-Übertragung über den Datenkanal |

Video- und Audiodateien spielen direkt in der Chatblase ab und bieten einen Download-Link (Zugriff nur mit Login).
