🏠 [Start](Home) · 🇬🇧 [English version](Local-Intercom-and-House-Conference)

Lokale 1:1-Gespräche, Rundrufe, WebRTC Full-Mesh-Hauskonferenzen, Türöffner und Besucher-Schnappschüsse.

## 1:1-Anruf & Beidseitige Zustimmung (*Mutual Consent*)

1. Öffne den Reiter **Chat**. Dort siehst du die Stationen. Eine [automatisch angemeldete Station](Einstellungen#2-erreichbarkeit-auf-allen-ha-seiten-reachability) ist sichtbar, auch wenn sie keine Anrufe empfangen kann. **🧪 Experimentell** · Passive Stationen und Erreichbarkeit auf allen HA-Seiten.
2. Tippe bei einer Station auf **📹 Video** oder **🎙️ Audio** (oder auf **Rundruf** für alle Stationen – *First-to-answer*-Prinzip).
3. Auf der angerufenen Station klingelt es bis zu **45 Sekunden** (`CALL_RING_TIMEOUT`). Kamera und Mikrofon werden **erst nach Klick** auf *Mit Video annehmen* oder *Nur Audio annehmen* freigegeben.

> [!NOTE]
> Über **HTTP** (ohne HTTPS) ist ein Kamerazugriff im Browser blockiert. ChatAssistant fällt dann automatisch in den Zuhören-Modus (`recvonly`), damit du zumindest zuhören kannst. Für volle Gegensprechfunktion immer **HTTPS** oder `localhost` nutzen.

Bei mehreren offenen HA-Tabs klingelt pro Gerät ein Tab. Auch in den anderen kannst du den Anruf annehmen, ablehnen oder beantworten. Im Hintergrund blinkt der Tab-Titel. Über **Browser-Benachrichtigungen erlauben** kannst du zusätzlich einen Hinweis einschalten.

## Wartender Anruf

Ist die andere Station im Gespräch, auf „Nicht stören“, abwesend oder nicht erreichbar, steht in ihrer Zeile ein Telefon mit Uhr. Ein Tipp darauf merkt den Anruf vor. Nach einem Anruf, der besetzt war oder nicht angenommen wurde, bietet die Karte dasselbe an.

- **Wann gefragt wird.** Erst wenn beide Stationen zwei Minuten lang durchgehend frei sind. Während „Nicht stören“ oder „Lautlos“ fragt ChatAssistant nicht.
- **Was gefragt wird.** Auf dem Gerät des anderen erscheint lautlos eine Frage mit **Jetzt anrufen**, **In 10 Minuten** und **Heute nicht**. Erst **Jetzt anrufen** startet einen normalen Anruf. Vorher sind Mikrofon und Kamera aus.
- **Ohne Antwort.** Die Frage verschwindet nach einer Minute und kommt frühestens zehn Minuten später wieder.
- **Was du siehst.** In der Zeile steht „Anruf wartet“. Warum der andere gerade nicht kann, zeigt der wartende Anruf nicht. Auch ein „Heute nicht“ sieht für dich aus wie das normale Ende.
- **Wann es endet.** Um 22 Uhr, frühestens aber nach zwei Stunden, oder sobald du den Anruf in der Zeile löschst. Nach „Heute nicht“ kannst du es am nächsten Tag wieder versuchen.

Je Station können fünf Anrufe warten. Sie überstehen einen Neustart von Home Assistant und gelten nur zwischen Stationen in deinem Zuhause, nicht für Freunde und Räume. Die Karte muss auf beiden Geräten geöffnet sein.

## Bildschirmfreigabe

**🧪 Experimentell** · Im Videoanruf oder in der Hauskonferenz kannst du über die Anrufleiste teilen, wenn die [Bildschirmfreigabe](Einstellungen#3-bildschirmfreigabe-screen_share) für Hausanrufe erlaubt ist.

| Gerät oder App | Bildschirm teilen | Ton mitschicken |
| --- | --- | --- |
| Chrome am PC über HTTPS | Ja | Optional, ab Werk aus |
| Edge, Firefox oder Safari am Desktop über HTTPS | Ja | Nein |
| HA-App für iOS oder Android, Handy-Browser | Nur zuschauen | Nein |
| HA-App am Mac | Ungetestet | Ungetestet |

Ist die Freigabe eingeschaltet, bleibt der Knopf bei fehlender Berechtigung, unsicherer Verbindung oder ungeeignetem Gerät ausgegraut. Tippe darauf, um den Grund und Hinweise zur Abhilfe zu sehen. Bei vollständig ausgeschalteter Freigabe ist der Knopf ausgeblendet.

**Fernsteuerung (G7)** ist ein experimentelles Konzept und bisher nicht umgesetzt. Wer zuschaut, kann weder Maus noch Tastatur steuern.

## Mehrteilnehmer-Hauskonferenz (WebRTC Full-Mesh)

Im Haus verbinden sich 2 bis 6+ Stationen direkt untereinander als **WebRTC Full-Mesh** (Ende-zu-Ende verschlüsselt mit DTLS-SRTP), ohne dass ein externer SFU- oder Media-Server nötig ist:

| Teilnehmer | Grid-Layout |
| :--- | :--- |
| **1** | Großes Einzelbild |
| **2** | 1×2 Zweispalten-Ansicht (auf schmalen Handys gestapelt) |
| **3–4** | 2×2 Kachel-Grid |
| **5–6** | 3×2 Breitwand-Grid |

* Jede Kachel zeigt den Stationsnamen, aktiven Sprecher-Indikator und ggf. das Stumm-Symbol (`🔇`).
* In-Call-Chat und Live-Untertitel werden an alle Teilnehmer der Konferenz verteilt.
* Ein Klick auf **✕ Konferenz verlassen** trennt nur die eigene Station; die übrigen Teilnehmer sprechen unterbrechungsfrei weiter.

### Freunde als Gäste in der Hauskonferenz

In einer laufenden Konferenz kannst du über **`⋯ → 👤+ Freund einladen`** bis zu **3 Freunde** (andere Home Assistants) als Gäste hinzuholen:
* Beide Home Assistants vermitteln nur das Signaling; Audio/Video fließt weiter direkt per WebRTC zwischen den Geräten.
* Gäste sehen auch den Konferenz-Chat (Text und Fotos) und Live-Untertitel; ihre Sätze landen im Protokoll und jeder Gast erhält ein eigenes Protokoll *„Konferenz bei …“*.
* Videos und Sprachnachrichten bleiben aus Bandbreiten-/Datenschutzgründen im Haus (Gäste sehen stattdessen einen Hinweis).
* Persönliche Freunde darf nur deren Besitzer einladen.

## Türöffner & Schnellantworten (`door_entity`)

Hinterlegst du in der Kartenkonfiguration `door_entity`, erscheint in der Anrufleiste der Button **🔓**:

| Entitätstyp | Ausgeführte Aktion |
| :--- | :--- |
| `lock.*` | `lock.unlock` |
| `button.*` | `button.press` |
| `switch.*` | `switch.turn_on` |

Die Einblendung **Haustür entriegelt! ✓** bestätigt die Auslösung. Klingelt eine Türklingel bei dir an, stehen im Anruffenster zusätzlich die Schnellantworten **Paket ablegen**, **Komme gleich** und **Später**. Bei Anrufen zwischen Stationen erscheinen sie nicht.

## Besucher-Schnappschüsse & DSGVO-Archiv

* **Schnappschüsse.** Nutze **`⋯ → 📸`** im Videoanruf. Wenn du zusätzlich beim Annehmen eines Videoanrufs ein Standbild speichern möchtest, schalte automatische Schnappschüsse unter **Konfigurieren → 🔒 Datenschutz & Statistik → Datenschutz & Speicherdauer** ein. Die Option ist ab Werk aus.
* **Geschützter Speicherort:** Bilder liegen unter `/config/chatassistant/snapshots/` (nicht öffentlich in `/config/www/`!) und werden ausschließlich angemeldeten Home-Assistant-Nutzern über `/api/chatassistant/snapshot/<dateiname>` ausgeliefert.
* **Auto-Pruning:** Maximal **50 Schnappschüsse** (max. 5 MB pro Bild); standardmäßig werden Bilder nach 14 Tagen gelöscht. Die Frist lässt sich unter Datenschutz ändern.
* **Lightbox im Reiter „Anrufe“:** Klick auf ein Vorschaubild öffnet Zoom, Download (`⬇️ Speichern`) und sofortige DSGVO-Löschung (`🗑️ Löschen`).

## Medien im Anruf-Chat

Während jedes Gesprächs (lokal, Konferenz, Partner/Freund, Raum-Code) lassen sich im Chat-Drawer **Fotos**, **Videos** und **Sprachnachrichten (max. 3 Minuten)** per `📎`, `📷` (Schnappschuss vom eigenen Bild) oder `🎤` senden:

| Verbindungsart | Maximale Dateigröße | Speicherort / Löschung |
| :--- | :--- | :--- |
| **Eigenes Home Assistant** | **20 MB** | `/config/chatassistant/call_media/`, **24 Stunden** abrufbar, danach löscht die nächste Bereinigung die Datei (alle 6 Stunden und beim Start) |
| **Partner / Freund (HA)** | **8 MB** | Inline-Übertragung über die gesicherte Verbindung |
| **Raum-Code** | **1,5 MB** | Verschlüsselt über den öffentlichen Broker `0.peerjs.com` |

Video- und Audiodateien spielen direkt in der Chatblase ab und bieten einen Download-Link (Zugriff nur mit Login).

## Gespräche überleben Ansichtswechsel

* **Globales Gesprächsfenster (`<chatassistant-dock>`):** Laufende 1:1-Anrufe, Hauskonferenzen, Raum-Anrufe und FRITZ!Box-Festnetztelefonate bleiben beim Dashboard-Wechsel, beim Öffnen anderer Home-Assistant-Seiten (Einstellungen, Medien, Energie) oder im Bearbeitungsmodus durchgehend aktiv. Sobald keine Karte sichtbar ist, erscheint ein in alle 4 Ecken verschiebbares PiP-Fenster mit **Mikrofon**, **Lautsprecher**, **Browser-PiP**, **Vergrößern** (Voll-Modal), **Zur Karte** und **Auflegen**.
* **Kachel-Minimierung & Reload-Schutz:** Kachel-Karten (`layout: tile`) lassen sich auch mitten im Gespräch zuklappen, während der Ton bzw. das Video im Dock weiterläuft. Öffnest du wieder eine Ansicht mit ChatAssistant-Karte, übernimmt sie das Gespräch und das Fenster verschwindet. Bei einer versehentlichen Seitenaktualisierung (`F5`) während einer laufenden Hauskonferenz erscheint für 20 Sekunden ein **Wieder beitreten**-Banner.

## Wechsel zwischen WLAN und Mobilnetz

Reißt die Verbindung ab, weil das Handy das WLAN verlässt oder zurückkommt, handelt die Karte über das neue Netz einen neuen Weg aus (ICE-Restart), statt aufzulegen. Das gilt für Einzelgespräche, die Hauskonferenz, Freunde als Gäste und Raum-Anrufe.

* Währenddessen steht „Verbindung wird wiederhergestellt …“ da. Aufgelegt wird erst, wenn 30 Sekunden lang nichts klappt.
* Hausinterne Gespräche starten ohne STUN/TURN; beim Neuaufbau nimmt die Karte die eingestellten Server dazu (nicht im Datenschutzmodus „nur lokal“).
* Freunde und entfernte Häuser brauchen dafür ebenfalls eine aktuelle ChatAssistant-Version.

## Direktchat und Nachrichtenaktionen

Öffne über die Chat-Schaltfläche neben einer erreichbaren Station, einem Freund oder deinem Raum-Partner einen Direktchat. Lange drücken oder rechtsklicken öffnet das Nachrichtenmenü. Dort findest du je nach Nachricht Reaktionen, Antworten mit Zitat, Kopieren, Speichern und Weiterleiten an einen anderen Chat-Kontakt. Eigene Textnachrichten kannst du bis zu 15 Minuten bearbeiten und eigene Nachrichten bis zu 24 Stunden für alle löschen. Beim Weiterleiten wird die Nachricht für den Zielkontakt neu verschlüsselt. Ist der ursprüngliche Anhang abgelaufen, kann die Karte ihn nicht erneut versenden.

Direktchat-Verlauf und die Anfrage für streng verschlüsselte Speicherung stellst du unter **Datenschutz & Speicherdauer** ein. Siehe [Einstellungen](Einstellungen) und [Dashboard-Karte](Dashboard-Karten-und-Bedienung).

Mit **Anheften** hältst du eine Nachricht oben im Chat fest. Je nach eingerichteten Integrationen kannst du einen Text auch auf einem Echo vorlesen lassen, in Brainstorm oder einer Home-Assistant-Aufgabenliste merken oder den KI-Assistenten um einen Antwortvorschlag, eine Übersetzung oder eine Zusammenfassung bitten. Wenn du eine dieser Aktionen wählst, geht der ausgewählte Text an Home Assistant und bei Nutzung eines externen Dienstes an dessen Anbieter.

## Fehlerbehebung

Fehlt eine Station, öffne auf dem anderen Gerät die Karte und prüfe die Verbindung. Ist die Station sichtbar, klingelt aber nicht, prüfe ihre Präsenz und **Nicht stören**. Wenn Bild oder Ton fehlen, prüfe die Browserfreigaben und die gewählten Geräte. Siehe [Fehlerbehebung](Fehlerbehebung-und-FAQ).
