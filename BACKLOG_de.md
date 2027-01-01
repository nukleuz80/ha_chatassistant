# 📋 ChatAssistant – Produkt-Backlog & Feature-Roadmap

Dieses Backlog enthält alle geplanten Erweiterungen, Markt-Must-Haves (basierend auf der Wettbewerbsanalyse führender Systeme wie DoorBird, 2N, Ring, Nest und Matrix) sowie architektonische Meilensteine für **ChatAssistant**.

---

## 🎯 Übersicht der Epics & Priorisierung

| Priorität | Epic / Feature | Beschreibung | Geplante Version | Status |
| :--- | :--- | :--- | :--- | :--- |
| **P1 – Must-Have** | **Türöffner & Quick Actions** | Direktes Entriegeln von Haustür / Gartentor im laufenden Videoanruf | `v1.2.0` | ✅ Erledigt |
| **P1 – Messenger** | **Telegram Chat-Brücke (Bidirektional)** | Nachrichten zwischen ChatAssistant & Telegram senden/empfangen | `v1.6.0` | ✅ Erledigt |
| **P1 – Design** | **WashData / AI Session UI-Redesign** | Modernes Card-Design (Tile-, Detail- & Panel-Layouts, Pro Card / Bubble Card Ästhetik) | `v1.6.0` | ✅ Erledigt |
| **P2 – Messenger** | **WhatsApp Chat-Brücke (Bidirektional)** | Anbindung über lokales Baileys/Web-Gateway oder Meta Cloud API | `v1.7.0` | ✅ Erledigt |
| **P2 – Messenger** | **Signal Chat-Brücke (Bidirektional)** | E2EE Nachrichten über Signal-CLI REST API | `v1.7.0` | ✅ Erledigt |
| **P1 – Datenschutz** | **Anonymer Raum-Code & Magic Invite** | Remote-Verbindung ohne Weitergabe von Nabu Casa URLs oder IP-Adressen | `v1.3.0` | ✅ Erledigt |
| **P1 – Must-Have** | **Vordefinierte Schnellantworten** | 1-Klick-Ansagen für Paketboten & Besucher am Lautsprecher | `v1.2.0` | ✅ Erledigt |
| **P1 – Must-Have** | **Rufgruppen & Paralleles Klingeln** | Simultaner Ruf an alle Wandtablets ("First-to-answer" Prinzip) | `v1.2.0` | ✅ Erledigt |
| **P2 – Sicherheit** | **Klingel-Historie & Gesprächsverlauf** | Lückenloses lokales Anrufprotokoll mit Status, Dauer & Zeitstempeln | `v1.2.0` | ✅ Erledigt |
| **P2 – Mobil** | **Mobile Companion Push-Aufweckung** | Actionable Notifications mit Live-Bild auf Android/iOS | `v1.4.0` | ✅ Erledigt |
| **P3 – Komfort** | **„Bitte nicht stören“ (DND) & Schlafmodus** | Zeitgesteuerte Stummschaltung einzelner Stationen (Kinderzimmer) | `v1.4.0` | ✅ Erledigt |
| **P3 – Audio/DSP** | **Hardware-Echounterdrückung (AEC)** | Erweiterte WebRTC-Constraints & Kalibrierung für Wandtablets | `v1.4.0` | ✅ Erledigt |
| **P4 – Ausbau** | **Mehrteilnehmer-Konferenz** | Gruppen-Videoanrufe mit 3+ Stationen im Haus | `v2.0.0` | ✅ Erledigt |
| **P4 – KI** | **KI-Gesprächszusammenfassung** | Lokale LLM-Zusammenfassung von Sprachnachrichten via Assist | `v1.8.0` | ✅ Erledigt |
| **P3 – Netzwerk** | **Multi-Provider Remote-Federation (Nabu Casa, Cloudflare, Tailscale)** | Asymmetrische Verbindungen & Provider-Mix (Cloudflare Tunnel Bypass, Tailscale Funnel/MagicDNS, TURN-Relay Fallback) | `v2.1.0` | ✅ Erledigt |
| **P1 – Messenger** | **Messenger-Module: Chats wie in der App** | Reiter „💬 Chats“ mit Chatliste, Verlauf, Fotos, Lesehaken; jedes Modul ein-/ausschaltbar | `v2.3.0` | ✅ Erledigt |
| **P1 – Messenger** | **Telegram mit eigenem Konto (Telethon)** | Anmeldung per Code in den Optionen, Live-Nachrichten, Gelesen-Abgleich mit dem Handy | `v2.3.0` | ✅ Erledigt |
| **P1 – Messenger** | **WhatsApp als gekoppeltes Gerät** | Wie WhatsApp Web über lokales Gateway (WAHA), Kopplung per QR-Code im Chats-Reiter | `v2.4.0` | ✅ Erledigt |
| **P1 – Messenger** | **Signal: neue Nummer oder gekoppeltes Gerät** | Registrierung in den Optionen (Captcha + Code) oder Kopplung per QR; lokaler Verlauf; neuer Chat per Nummer | `v2.5.0` | ✅ Erledigt |
| **P1 – Stabilität** | **Telefon-App: Asterisk-Absturz (Illegal instruction)** | 13.12. 22:20 stürzte Asterisk 20.11.1 (Alpine) kurz nach mehreren gleichzeitigen WebSocket-Anmeldungen der Karte am AOR `ca` mit SIGILL ab; App blieb aus, weil der Watchdog in der Installation aus war. Sofortmaßnahme: App gestartet, Watchdog eingeschaltet. Offen: Ursache eingrenzen (Mehrfach-Registrierungen der Karte begrenzen, `max_contacts`/`remove_existing`), Integration meldet ausgefallene App als Reparatur und startet sie neu | #153–#156 | ✅ Erledigt `v2.75.3` |
| **P3 – Sicherheit** | **Signal-App ohne API-Passwort** | signal-cli-rest-api hat keine Anmeldung; der Port ist zu, aber andere Apps im internen Netz könnten sie erreichen – kleinen Auth-Proxy ergänzen. Blockiert: Die API kann nicht nur auf localhost lauschen (`PORT` nimmt nur eine Zahl), ein Proxy davor ließe Port 8081 daneben offen; bräuchte iptables (NET_ADMIN) oder eine Bind-Option im Original | – | ⛔ Blockiert |
| **P3 – Wartung** | **WAHA-Image fest pinnen** | `addon/waha/build.yaml` nutzt die gleitenden Tags `gows`/`gows-arm`, `config.yaml` sagt `2026.12.0`; festen Versions-Tag eintragen für reproduzierbare Builds (Befund aus R2, #150) | – | ✅ Erledigt Add-on `2026.12.1` (gows-2026.11.1) |
| **P2 – Messenger** | **Messenger: Fotos/Sprachnachrichten senden, Antworten, Suche im Verlauf** | 📎 Anhänge, 🎤 Aufnahme (ffmpeg), ▶ Abspielen, ↩ Antworten, 🔍 Suche mit Sprung | `v2.6.0` | ✅ Erledigt |
| **P2 – Messenger** | **Matrix-Modul** | Jeder Homeserver, Passwort oder Token, Medien, Antworten, Suche, Einladungen, Bridges | `v2.8.0` | ✅ Erledigt |
| **P1 – Verteilung** | **Karte kommt mit der Integration** | Karte von der Integration ausgeliefert und geladen, Marketplace-Installation ohne Ressourcen, öffentliches Repository | `v2.8.1` | ✅ Erledigt |
| **P1 – Transkription** | **Transkription über Home Assistant** | Live-Untertitel über die STT-Engine von HA (Satzerkennung in der Karte, Rückfall auf Browser), Sprachnachrichten abschreiben (automatisch + 📝, lange Nachrichten in Stücken), Optionsschritt, Dienst `transcribe` | `v2.9.0` | ✅ Erledigt |
| **P1 – Fehler** | **Gespräch/Konferenz bleibt nach Verlassen der Ansicht offen** | Karte legt beim Entfernen auf und meldet sich ab; Backend räumt beim Neuanmelden auf | `v2.9.1` | ✅ Erledigt |
| **P1 – Fehler** | **Ohne HTTPS bricht der Konferenzbeitritt ab** | Nur-Zuhören-Modus (recvonly), Hinweis mit Abhilfe, Ton ohne Kamera | `v2.9.2` | ✅ Erledigt |
| **P1 – Fehler** | **Anruf-Wettläufe & Partner-Anrufe** | Späte Klicks prüfen, Partner-Anruf nur an freie Stationen, Konferenz-Bild bei 3+ Stationen | `v2.9.3` | ✅ Erledigt |
| **P0 – Fehler** | **v2.9.3 lädt nicht · Anruf-Chat kommt nicht an** | Neu auf 2.9.2 aufgebaut, Chat-Felder dürfen leer sein, „Nicht zugestellt“ | `v2.9.4` | ✅ Erledigt |
| **P2 – Design** | **Einheitliches Design & Bedienung** | mdi-Icons, Knopf-System, Theme-Farben, Toasts & Dialoge statt Pop-ups | `v2.10.0` | ✅ Erledigt |
| **P1 – Transkription** | **Gesprächsprotokolle** | Protokoll als Textdatei, Verlauf-Knopf mit Download, Konferenz-Text nicht mehr verloren | `v2.11.0` | ✅ Erledigt |
| **P1 – Sicherheit** | **Partner-Chat prüfen, Rückfrage beim Leeren, einheitliche Hinweise** | Fehlersuche nach 2.11.0 | `v2.11.1` | ✅ Erledigt |
| **P2 – Verlauf** | **„Nicht erreicht“, Rundruf-Name, Löschrecht** | Fehlersuche | `v2.11.2` | ✅ Erledigt |
| **P1 – Sicherheit** | **Protokoll nur im Gespräch, reservierte Stations-IDs, kein Selbstanruf** | Fehlersuche | `v2.11.3` | ✅ Erledigt |
| **P2 – Anrufe** | **Zeitlimit für Partneranrufe, verständliche Ablehnungsgründe** | Fehlersuche | `v2.11.4` | ✅ Erledigt |
| **P2 – Messenger** | **Chatliste trotz defektem Modul, Dienstfehler bei besetzt/Selbstanruf** | Fehlersuche | `v2.11.5` | ✅ Erledigt |
| **P3 – Design** | **Klare Worte statt Jargon, Pillen gestaltet** | Fehlersuche | `v2.11.6` | ✅ Erledigt |
| **P1 – Sicherheit** | **Sichere Raum-Codes, nur Raumpartner, Kopieren ohne HTTPS** | Fehlersuche | `v2.11.7` | ✅ Erledigt |
| **P1 – Datenschutz** | **KI-Zusammenfassung nur an Beteiligte** | Fehlersuche | `v2.11.8` | ✅ Erledigt |
| **P3 – Design** | **MDI statt Emoji, Verbindung prüfen als Hinweis** | Fehlersuche | `v2.11.9` | ✅ Erledigt |
| **P2 – Bedienung** | **Dienste übersetzt, Meldung bei zu langen Nachrichten** | Fehlersuche | `v2.11.10` | ✅ Erledigt |
| **P2 – Design** | **Dialoge im hellen Design lesbar (Schließen-X, Flächen)** | Fehlersuche | `v2.11.11` | ✅ Erledigt |
| **P1 – Datenschutz** | **Kein Transkript im Bus-Ereignis (Recorder), echte Entitäts-IDs in der Doku** | Fehlersuche | `v2.11.12` | ✅ Erledigt |
| **P1 – Fehler** | **Anrufverlauf übersteht vollen Browser-Speicher** | Fehlersuche | `v2.11.13` | ✅ Erledigt |
| **P1 – Fehler** | **Station meldet sich nach HA-Neustart erneut an** | Fehlersuche | `v2.11.14` | ✅ Erledigt |
| **P1 – Fehler** | **Fotos aus der Dateiauswahl kommen an, Grenzen für Stations-Chat** | Fehlersuche | `v2.11.15` | ✅ Erledigt |
| **P1 – Sicherheit** | **Chat nur zwischen Gesprächspartnern** | Fehlersuche | `v2.11.16` | ✅ Erledigt |
| **P1 – Sicherheit** | **Untertitel nur zwischen Gesprächspartnern** | Fehlersuche | `v2.11.17` | ✅ Erledigt |
| **P3 – Design** | **Klarerer Stationsstatus (Farbe, Klingelt, Konferenz)** | Fehlersuche | `v2.11.18` | ✅ Erledigt |
| **P3 – Bedienung** | **Verlauf: Heute/Gestern und lesbare Dauer** | Fehlersuche | `v2.11.19` | ✅ Erledigt |
| **P3 – Design** | **Kontrollkästchen in Theme-Farbe** | Fehlersuche | `v2.11.20` | ✅ Erledigt |
| **P3 – Bedienung** | **Raum-Code-Dialog: Seiten statt Rollen, gleiche Feldhöhe** | Fehlersuche | `v2.11.21` | ✅ Erledigt |
| **P2 – Design** | **Gesprächsansicht: Name, Uhr, Avatar bei Sprachanruf** | Fehlersuche | `v2.11.22` | ✅ Erledigt |
| **P2 – Fehler** | **Dauer angenommener Anrufe im Verlauf** | Fehlersuche | `v2.11.23` | ✅ Erledigt |
| **P3 – Bedienung** | **Freundlichere Texte beim Anrufen** | Fehlersuche | `v2.11.24` | ✅ Erledigt |
| **P2 – Fehler** | **Konferenz im Verlauf, Protokoll am richtigen Eintrag** | Fehlersuche | `v2.11.25` | ✅ Erledigt |
| **P3 – Fehler** | **KI-Zusammenfassung: Konferenz und Anruf getrennt** | Fehlersuche | `v2.11.26` | ✅ Erledigt |
| **P2 – Fehler** | **Anruf-Chat: Überlauf am Handy, Enter bei Wortvorschlag, größere Knöpfe** | Fehlersuche | `v2.11.27` | ✅ Erledigt |
| **P3 – Fehler** | **Kopfzeile auf dem Handy, einheitlicher Stationsname** | Fehlersuche | `v2.11.28` | ✅ Erledigt |
| **P2 – Fehler** | **Stationsliste und Hauskonferenz auf dem Handy abgeschnitten** | Fehlersuche | `v2.11.29` | ✅ Erledigt |
| **P2 – Fehler** | **Verlauf und Reiter auf dem Handy** | Fehlersuche | `v2.11.30` | ✅ Erledigt |
| **P2 – Bedienung** | **Hinweis, wenn die Gegenseite auflegt oder die Verbindung verliert** | Fehlersuche | `v2.11.31` | ✅ Erledigt |
| **P1 – Fehler** | **Gespräch hing nach Verbindungsabbruch (v. a. Raum-Code)** | Fehlersuche | `v2.11.32` | ✅ Erledigt |
| **P2 – Fehler** | **Raum-Code-Anruf klingelte endlos** | Fehlersuche | `v2.11.33` | ✅ Erledigt |
| **P3 – Fehler** | **Raum-Anruf endet, wenn der Kumpel den Raum verlässt** | Fehlersuche | `v2.11.34` | ✅ Erledigt |
| **P3 – Bedienung** | **Eingehender Anruf: Warnungsdialog und Fokus auf Annehmen** | Barrierefreiheit | `v2.11.35` | ✅ Erledigt |
| **P2 – Fehler** | **Stumm-Knopf zeigte nach Neuaufbau „Mikrofon an“** | Fehlersuche | `v2.11.36` | ✅ Erledigt |
| **P2 – Fehler** | **Gesprächsansicht nicht mehr bei jeder Stationsänderung neu aufbauen** | Fehlersuche | `v2.11.37` | ✅ Erledigt |
| **P3 – Fehler** | **Schnappschuss und späte Zusammenfassung bauen das Gespräch nicht mehr neu auf** | Fehlersuche | `v2.11.38` | ✅ Erledigt |
| **P2 – Fehler** | **Konferenz-Kacheln einzeln aktualisieren statt Neuaufbau** | Fehlersuche | `v2.11.39` | ✅ Erledigt |
| **P3 – Fehler** | **Wiederverbinden im Gespräch baut die Ansicht nicht mehr neu auf** | Fehlersuche | `v2.11.40` | ✅ Erledigt |
| **P3 – Bedienung** | **Zähler für neue Chat-Nachrichten im Gespräch** | Bedienung | `v2.11.41` | ✅ Erledigt |
| **P3 – Bedienung** | **Fotos im Gesprächs-Chat vergrößern** | Bedienung | `v2.11.42` | ✅ Erledigt |
| **P2 – Fehler** | **iPhone zeigt nur das eigene Bild** | Fehlersuche | `v2.11.43` | ✅ Erledigt |
| **P2 – Fehler** | **Eigenes Konferenzbild als volle Kachel, Diagnose schwarzer Kacheln** | Fehlersuche | `v2.11.44` | ✅ Erledigt |
| **P2 – Fehler** | **Empfangsdiagnose in der Konferenz-Kachel** | Fehlersuche | `v2.11.45` | ✅ Erledigt |
| **P2 – Fehler** | **iPhone zeichnet Konferenzvideo nicht (Template)** | Fehlersuche | `v2.11.46` | ✅ Erledigt |
| **P2 – Bedienung** | **Eindeutige Gerätenamen, Umbenennen auf der Karte** | Bedienung | `v2.11.47` | ✅ Erledigt |
| **P2 – Transkription** | **Zustimmung vor dem Mitschreiben** | Knopf „Mitschreiben“, jede Stimme nur mit Zustimmung | `v2.11.48` | ✅ Erledigt |
| **P2 – Fehler** | **Mitschreiben auf dem iPhone, Telegram-Besucherfoto** | Fehlersuche | `v2.11.49` | ✅ Erledigt |
| **P2 – Feature** | **Gesprächsverlauf, Teilprotokoll beim Verlassen, KI-Auswertung** | Transkription | `v2.11.50` | ✅ Erledigt |
| **P1 – Design** | **Startseite im WashData-Stil, Reiter Protokolle, Download-Formate, Protokoll-Verlust beim Chatten** | Design / Transkription | `v2.11.51` | ✅ Erledigt |
| **P1 – Fehler** | **Protokolle doppelt in der Liste, alte Titel doppelt, Aufräumen + Ablauftest** | Transkription | `v2.11.52` | ✅ Erledigt |
| **P1 – Fehler** | **Raum-Code: gestörte Vermittlung ehrlich anzeigen; Echte-HA-Tests** | Raum / Tests | `v2.11.53` | ✅ Erledigt |
| **P2 – Fehler** | **Dienste lehnen ab, wenn der Eintrag nicht geladen ist; Test Einrichtung/Optionen/Dienste** | Dienste / Tests | `v2.11.54` | ✅ Erledigt |
| **P1 – Fehler** | **Raum-Code: Signale im PeerJS-Format, große Inhalte in Stücken** | Raum | `v2.11.55` | ✅ Erledigt |
| **P1 – Funktion** | **Mitschreiben mit externen Partnern: Raum-Protokolle gespeichert, Zustimmung über Nabu Casa** | Transkription | `v2.11.56` | ✅ Erledigt |
| **P1 – Funktion** | **Videos und Sprachnachrichten im Anruf-Chat (Konferenz, Gegensprechen, Nabu Casa, Raum)** | Anruf-Chat | `v2.12.0` | ✅ Erledigt |
| **P1 – Funktion** | **Benutzernamen neben Gerätenamen, Anruf-Ansage auf Echo-Geräten mit eigenem Text und Ruhezeit** | Anrufe | `v2.13.0` | ✅ Erledigt |
| **P2 – Fehler** | **Eigenes Namensschild zeigt den Benutzernamen (z. B. „iPhone (Alex)“)** | Karte | `v2.13.2` | ✅ Erledigt |
| **P2 – Funktion** | **Eigener Reiter je Messenger (Telegram, WhatsApp, Signal, Matrix) statt „Chats“** | Karte | `v2.13.3` | ✅ Erledigt |
| **P2 – Transkription** | **Transkription auf echten Geräten prüfen** | Untertitel in der Android-/iOS-App, Firefox und am Wandtablet im echten Gespräch testen (Echo, Lautstärke, Latenz) | – | 🔁 In D3 (Gerätetest B4) übernommen, inkl. Echo/Lautstärke/Latenz |
| **P3 – Funktion** | **Online-Sensor pro Freund** | Verbindungs-Sensor je Freund für Automationen und Dashboard (persönliche anfangs deaktiviert) | – | ✅ Erledigt `v2.20.0` |
| **P3 – Messenger** | **Matrix: verschlüsselte Räume** | E2EE mit Crypto-Store (vodozemac/matrix-nio), Geräteverifizierung | – | ⏸ Zurückgestellt (02.12., auf Wunsch) |
| **P2 – Messenger** | **Medienverlauf pro Chat (Medien, Dokumente, Links) wie bei WhatsApp** | Messenger | – | ✅ Erledigt `v2.21.0` |
| **P2 – Funktion** | **Anrufbuch in Home Assistant und Reiter „Statistik“ (Rangliste, Verlauf, Wochenraster, Rekorde, „Lange nicht gesprochen“)** | Anrufe | – | ✅ Erledigt `v2.22.0` |
| **P3 – Funktion** | **Statistik Etappe 3: Messenger-Zähler (optional) und Sensoren „Gesprächszeit heute/Monat“, „Verpasste Anrufe heute“** | Nachrichten pro Chat ab Einschalten zählen; Sensoren für Dashboard/Automationen | – | ✅ Erledigt `v2.23.0` |
| **P2 – Messenger** | **Geplante Nachrichten (Uhrzeit wählen, Schnellauswahl, Liste pro Chat, jetzt senden/löschen, alle Module)** | Messenger | – | ✅ Erledigt `v2.24.0` |
| **P1 – Anrufe** | **Push aufs Handy mit Antwort-Knöpfen (Geht gerade nicht/Bin einkaufen/unterwegs, eigener Text, Ablehnen), verpasster Anruf mit Zurückrufen** | Anrufe | – | ✅ Erledigt `v2.25.0` |
| **P3 – Karte** | **Versionsnummer oben neben „ChatAssistant“** | Karte | – | ✅ Erledigt `v2.26.0` |
| **P1 – Anrufe** | **Stumm im Gespräch: andere sehen 🔇, Hinweis „Du bist stumm“, Hinweis beim Sprechen, Taste M** | Anrufe | – | ✅ Erledigt `v2.27.0` |
| **P2 – Remote** | **Eigene Adressen in der Karte (Nabu Casa, Tailscale, Cloudflare, DuckDNS, Netzwerk-Einstellungen, eigene), nur für die eigenen Benutzer** | Remote | – | ✅ Erledigt `v2.28.0` |
| **P1 – Anrufe** | **Geräteauswahl: Mikrofon, Kamera und Lautsprecher (intern, Headset, Bluetooth) als Standard pro Gerät, Wechsel im Gespräch, Test mit gewähltem Gerät, Rückfall wenn es fehlt** | Idee 03.12. | – | ✅ Erledigt `v2.29.0` |
| **P1 – Anrufe** | **Anrufleiste auf schmalen Handys: linker und rechter Knopf abgeschnitten (7 Knöpfe)** | Befund 03.12. (iPhone) | – | ✅ Erledigt `v2.29.1` |
| **P1 – Anrufe** | **Anrufleiste: ⋯-Knopf öffnet eine zweite Zeile mit weiteren Knöpfen (wie FaceTime)** | Idee 03.12. | – | ✅ Erledigt `v2.30.0` |
| **P1 – Anrufe** | **Kamera wechseln Front/Rück im Gespräch (iPhone, Android)** | Idee 03.12. | – | ✅ Erledigt `v2.30.0` |
| **P1 – Anrufe** | **Gerätespezifische Funktionen ausblenden, wenn das Gerät sie nicht kann** | Idee 03.12. | – | ✅ Erledigt `v2.30.0` (Kamera drehen, Lautsprecher) |
| **P2 – Doku** | **Tailscale-Zugang: Verweis auf die Installation + 5-Schritt-Anleitung für Benutzer** | Idee 03.12. | `v2.35.4` | ✅ Erledigt `v2.35.4` |
| **P2 – Doku** | **Doku komplett überarbeiten (öffentliches Repo)** | README, Wiki und Bilder seit `v2.61.15`–`v2.61.17` und `v2.75.1` überarbeitet. Rest für Z2: DE/EN-Schnellstart aus README und Wiki auf frischem Test-HA durchspielen, Abweichungen korrigieren | – | ✅ Erledigt (24.12., DE/EN auf frischem Home Assistant 2026.10 durchgespielt) |
| **P2 – Support** | **Diagnose senden: anonymisierte Verbindungs- und Fehlerdaten auf Wunsch des Benutzers an uns, um Fixes zu bauen** | Idee 03.12. | `v2.35.4` | ✅ Erledigt `v2.35.4` |
| **P2 – Telefonie** | **SIP-Telefonie Etappe 1: lokale App mit Asterisk als IP-Telefon an der FRITZ!Box, ein- und ausgehende Festnetzanrufe in der Karte (Reiter Telefon), Push, Echo-Ansage, Lautlos, Verlauf, Tonwahl im Gespräch** | Idee 03.12. | – | ✅ Erledigt `v2.32.0` |
| **P1 – Telefonie** | **Karte bleibt nach Verbindungsabbruch (iOS im Hintergrund) unangemeldet und nutzt abgelaufene Anmeldelinks (401), rausrufen unmöglich** | Befund 03.12. | – | ✅ Erledigt `v2.33.1` |
| **P2 – Anrufe** | **Gespräch überlebt Ansichtswechsel: Telefonat/Anruf läuft weiter beim Wechsel der Dashboard-Ansicht oder HA-Seite (globales Gesprächsfenster über alle Ansichten), statt aufzulegen** | Idee 03.12. | `v2.36.0` | ✅ Erledigt `v2.36.0` |
| **P2 – Anrufe** | **Klingeltöne: 8 eingebaute zur Auswahl, eigene hochladen (für alle Geräte in HA gespeichert), getrennt für Anrufe und Festnetz, Probehören** | Wunsch 03.12. | `v2.34.0` | ✅ Erledigt `v2.34.0` |
| **P1 – Bug** | **Fernanruf mit Freund (Nabu Casa) ohne Ton und Bild: nur STUN, kein TURN → TURN-Relay von Home Assistant/Nabu Casa nutzen, Zugangsdaten in der Karte auffrischen** | Livetest 04.12. | `v2.34.1` | ✅ Erledigt `v2.34.1` |
| **P1 – Bug** | **Freundes-Anruf: Protokoll ging verloren, wenn die Gegenseite auflegte (remote call_end speicherte nicht)** | Livetest 04.12. | `v2.34.2` | ✅ Erledigt `v2.34.2` |
| **P1 – Datenschutz** | **Nabu-Casa-URL des Freundes verschleiern: nirgends in Karte/`friends/list`/Diagnose zeigen, nicht loggen (Warnungen nennen heute den Endpunkt), Einladungscode ohne lesbare URL (heute Base64), `sender_nabu_url` nicht bei jedem Signal, Anfragen-Limit gegen Durchprobieren** | Wunsch 04.12. | `v2.35.1` | ✅ Erledigt (`v2.35.0`–`v2.35.1`) |
| **P2 – Telefonie** | **FRITZ!Box-Telefonbuch: Namen bei Anrufen (Karte, Push, Echo, Anrufbuch) und Suche beim Wählen, Zugang über FRITZ!Box Tools oder eigenen Login** | Telefonie | – | ✅ Erledigt `v2.33.0` |
| **P2 – Telefonie** | **SIP-Telefonie Etappe 2 (Rest): Halten, an Station weiterleiten** | Telefonie | `v2.37.0` | ✅ Erledigt `v2.37.0` |
| **P2 – Telefonie** | **Kontakte der Smartphones über das FRITZ!Box-Telefonbuch (Google/iCloud-Abgleich der FRITZ!Box)** | Idee 03.12. | – | ✅ Erledigt `v2.33.0` |
| **P3 – Telefonie** | **Kontakte ohne FRITZ!Box: CardDAV direkt (iCloud/Google), Android-Kontaktauswahl im Browser** | Idee 03.12. | `v2.39.0` | ✅ Erledigt `v2.39.0` |
| **P3 – Telefonie** | **Anleitung/Option: FRITZ!Box per IP statt fritz.box, App meldet, wenn die FRITZ!Box nicht antwortet** | Befund 03.12. | `v2.40.0` | ✅ Erledigt `v2.40.0` |
| **P3 – Apps** | **Lokale Apps (Telefon, WAHA, Signal) als App-Repository installierbar machen statt Ordner nach /addons kopieren** | Befund v2.32.0 | `v2.41.0` | ✅ Erledigt `v2.41.0` |
| **P3 – Telefonie** | **SIP-Telefonie Etappe 3: sipgate und andere SIP-Anbieter, Festnetz auch unterwegs (TURN für Asterisk)** | Telefonie | `v2.42.0` | ✅ Erledigt `v2.42.0` |
| **P2 – Telefonie** | **Assist-Nebenstelle `*44`** (aus Analyse #315): interne Nebenstelle mit Echo-Test (#331), HA anrufen und lokalen Assist fragen (#332), DTMF-Kurzbefehl mit PIN-Sperre (#333) | Telefonie, Telefon-App | `v3.0.0-beta.8` | ✅ Erledigt `v3.0.0-beta.8` |
| **P2 – Messenger** | **Mehrfachauswahl (Löschen/Weiterleiten) und Gruppen-Member-Tags in der Karte** (#347), Fix abgelaufene Stummschaltung (#346), Wiki-Abgleich (#342/#343) | Karte, Doku | `v3.0.0-beta.9` | ✅ Erledigt `v3.0.0-beta.9` |
| **P2 – Messenger** | **Lange Signal-Sprachnachrichten (413)**: Aufnahme mit 32 kbit/s, verständliche Fehlermeldung, Log (#351); rc-Tags als Pre-release (#350) | Karte, Backend, CI | `v3.0.0-rc.1` | ✅ Erledigt `v3.0.0-rc.1` |
| **P2 – Messenger** | **Sprachqualität wählbar** (Sparsam/Standard/Hoch/HD, #356/#357); **Klingel-Live** Sprechen, Zuhören, einklappbare Ereignistabelle (#354/#355) | Karte, Backend | `v3.0.0-rc.2` | ✅ Erledigt `v3.0.0-rc.2` |
| **P3 – Messenger** | **Idee: Restzeit-Balken bei Sprachaufnahme** – aus exakt bekanntem Upload-Limit je Messenger und gewählter Qualitätsstufe berechnet; ab ~75 % orange, bei 10–15 % Rest rot. Analog Größenanzeige bei Bildern/Dateien | Karte | `v3.0.0-rc.3` | ✅ Erledigt `v3.0.0-rc.3` |
| **P2 – Messenger** | **Nachrichten-Menü** (⋯, Kopieren, Transkript/Ankunft aus der Blase, #360/#362); **Restzeit-Balken + Größenanzeige**, Matrix-Server-Limit, Qualitätsstufen gemessen (#361/#364); Wiki-Tests in CI (#363/#365) | Karte, Backend, CI | `v3.0.0-rc.3` | ✅ Erledigt `v3.0.0-rc.3` |
| **P2 – Qualität** | **„Fehler melden“** mit Vorschau, Schwärzung, GitHub-Übergabe, pro Protokolleintrag (#366/#367); **„Auf allen HA-Seiten“** als Dialog mit „Öffnen“ (#368/#369) | Karte, Backend, Wiki | `v3.0.0-rc.4` | ✅ Erledigt `v3.0.0-rc.4` |
| **P2 – Qualität** | iPhone-Test rc.4 (#370/#371): **Hilfe & Kontakt** statt Fehler-melden-Links in Protokollen; Restzeit-Balken nach gemessener Datenrate; runde Schließen-Knöpfe | Karte, Wiki | `v3.0.0-rc.5` | ✅ Erledigt `v3.0.0-rc.5` |
| **P1 – Türklingel** | **Autonomer Türassistent**: Modus aus/assistiert/autonom, frei gestaltbarer Gesprächsablauf mit Flow-Editor und Probelauf, Benachrichtigung nach jeder Antwort, Eufy-Talkback (Stereo 64k), nie automatisch öffnen (#373–#380) | Backend, Karte, Konzept | `v3.0.0-rc.6` | ✅ Erledigt `v3.0.0-rc.6` |
| **P1 – Türklingel** | Türassistent: Hardware-Abnahme an der T8200 (20 Durchgänge, Go/No-Go-Schwellen aus dem Konzept) | Test | nach ersten Releases | ⏳ Offen |
| **P3 – Türklingel** | Türassistent-Idee: Anwesenheit beachten: niemand zu Hause → „Nachricht hinterlassen?“, Sprachnachricht aufs Handy (Top 3) | Idee | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P3 – Türklingel** | Türassistent-Idee: Schnellantworten im Push (Komme gleich / Bitte abstellen / Morgen wiederkommen) → sofort gesprochen (Top 3) | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Bekannte Gesichter (Kamera/Frigate) → persönliche Begrüßung ohne „Wer ist da?“ (Top 3) | Idee | nach 1.0.0 | ✅ Erledigt `v1.1.0-beta.8` |
| **P3 – Türklingel** | Türassistent-Idee: Erwartete Sendungen aus Sendungsverfolgung → passende Ablage-Ansage, Unbekanntes vorsichtiger | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Besuchs-Zusammenfassung im Protokoll in einem Satz, optional mit Foto | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Haustürgeschäfte/Werbung höflich abweisen, Handwerker ohne Termin als Warnung | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Nachtmodus/Ruhezeiten: keine Ansprache, Licht an, stille Meldung | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Weitere Sprachen nach Englisch (FR, TR, PL …) je nach Pipeline | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Stimme, Du/Sie und Varianten der Begrüßung pro Ablauf | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Türklingel** | Türassistent-Idee: Optional KI-Freitext statt Stichwörter (Conversation-Pipeline wählt Schritt, Ablauf bleibt Grenze) | Idee | nach 1.0.0 | 💡 nach 1.0.0 |
| **P3 – Anrufe** | Browser Mod optional: Station mit Browser-Mod-Browser verknüpfen → bei Anruf/Klingel/Türassistent-Rückfrage Bildschirm an + zur CA-Ansicht navigieren, danach zurück (keine Abhängigkeit). Fertig samt Zuordnung in der Karte und QR-Klingel (#596), Test am echten Tablet steht aus | Claude | nach #395 | ✅ Erledigt `v1.1.0-beta.6` |
| **P2 – Türklingel** | Türassistent wiederholt bei „wie bitte“/Nicht-Verstehen sofort den letzten Satz, auf Englisch bei Englisch (#382 ff.) | Codex | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P2 – Karte** | Navigation per Drag & Drop/Langdruck sortieren und ausblenden, pro Benutzer (#395) | Codex | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P2 – Optionen** | Optionsmenü ruhiger: nur aktive Teile als Text (#398) | Codex | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P2 – Optionen** | Fix: Optionen unter „Erweitert“ wurden nicht gespeichert (#399) | Codex | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P2 – Aufräumen** | Alte/doppelte „lautlos“-Schalter am Hub entfernt, doppelte Namen mit Kurz-ID (#401) | Codex | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P2 – Doku** | Transkription lokal (Whisper/Wyoming) dokumentiert, Engines als lokal/Cloud gekennzeichnet (#402) | Codex | rc.7 | ✅ Erledigt `v3.0.0-rc.7` |
| **P1 – Sicherheit** | Sicherheitskonzept vor 1.0.0: SECURITY.md (Meldeweg), Bedrohungsmodell, CI-Scans (CodeQL/Bandit/pip-audit), Secret-Scanning+Dependabot, Audit aller WS-/HTTP-Endpunkte, Tests je Fund | Codex | vor 01.01. | ✅ Erledigt `v1.0.0-rc.2` (#411, #415–#419; externe Prüfung separat) |
| **P1** | Neustart der Versionsnummern bei 1.0.0 (alte Releases/Tags gesichert und entfernt, Changelog in docs/archive) | Maintainer 20.12. | `v1.0.0-rc.1` | ✅ Erledigt |
| **P2** | Schnellantworten im Türklingel-Push (#391) | Maintainer | `v1.0.0-rc.1` | ✅ Erledigt |
| **P1 – Sicherheit** | Externer Sicherheitscheck durch einen Prüfer mit eigener KI (Funde vertraulich melden) | Maintainer 20.12. | nach 1.0.0 | ⏳ Offen, wird nachgeholt |
| **P2 – Marketing** | Ankündigung „Versionsnummern neu ab 1.0.0“ (Discussion/angeheftetes Issue, Hinweis an Fork @DIAZGZA: Sync fork genügt) – Text liegt bereit | Maintainer 20.12. | 01.01.2027 mit stabilem 1.0.0 | ⏳ Offen |
| **P2 – Design** | Alle Chats (Messenger-Reiter + Anruf-Chat) im WhatsApp-Stil: Blasen links/rechts, Haken, Uhrzeit in der Blase, Kopf mit Avatar, Eingabeleiste unten, Chatliste mit Vorschau – ohne fremdes Logo/Name/Muster/Farben, Farben aus HA-Theme | Maintainer 20.12. | nach des Maintainers Screenshots, Codex (Label karte) | ⏳ Wartet auf Screenshots |
| **P2 – Anrufe** | **Lautlos-Modus pro Station (ohne Klingelton/Ansage/Push-Ton) mit Dauer, auch für Nicht stören; Schalter + Dienst `chatassistant.set_quiet`** | Anrufe | – | ✅ Erledigt `v2.31.0` |
| **P2 – Anrufe** | **Kontakte und Messenger-Chats stummschalten (8 h/1 Woche/immer), 🔕 in der Liste, pro Benutzer** | Anrufe/Messenger | `v2.35.5` | ✅ Erledigt `v2.35.5` |
| **P3 – Anrufe** | **Hauskonferenz: Teilnehmer für mich leiser/stumm, Gastgeber „Alle anderen stummschalten“** | Konferenz | `v2.35.5` | ✅ Erledigt `v2.35.5` |
| **P2 – Video** | **Gesichtseffekte für Kinder wie bei FaceTime (Masken, Rentiergeweih, Hüte, Brillen, folgen dem Kopf); lokal im Browser mit MediaPipe Face Landmarker, keine Cloud** | Idee 03.12. | `v2.38.0` | ✅ Erledigt `v2.38.0` |
| **P3 – Messenger** | **Nachrichtenarchiv in eigener SQLite-Datenbank (unbegrenzter Verlauf, Suche, WhatsApp-Export-Import)** | Optional unter *Datenschutz* + WhatsApp `.txt`/`.zip`-Import | `v2.43.0` | ✅ Erledigt `v2.43.0` |
| **P3 – Messenger** | **Discord-Bot-Modul** | Eigenes Modul über einen Discord-Bot (Alternative zur Matrix-Bridge) | – | ✅ Erledigt `v2.19.0` |
| **P3 – Alexa** | **Alexa/Echo als Sprach-Frontend für ChatAssistant, später optional Echo-Show-Bild** | Native Anfrage/Ausgabe über einen Alexa Custom Skill; Alexa-Routinen/Webhooks nur für feste Aktionen. Kein Zugriff auf den dauerhaften Echo-Mikrofon- oder Kamera-Stream; Echo Show als Anzeige ist eine separate Etappe. Details unten | – | ⏸️ Zurückgestellt |
| **P2 – Funktion** | **Freundesliste: externe Gesprächspartner speichern und wieder anrufen** | Etappe 1 (Freunde per Einladungscode, persönlich/gemeinsam, beliebig viele Remote-Partner), Etappe 2 (Raum-Freunde), Etappe 3 (Freunde in der Hauskonferenz), Etappe 4 (QR-Code), Chat/Untertitel für Gäste und Rückmeldung zur Einladung erledigt (Details Abschnitt 12) | `v2.18.1` | ✅ Erledigt |
| **P2 – Funktion** | **Versionshinweis zwischen Verbindungspartnern** | Dezent anzeigen, wenn Freund, Raum-Partner oder Station eine andere Version hat; kritisch nur, wenn das Protokoll nicht passt. Dazu „Seite neu laden“, wenn die Karte im Browser älter ist als die Integration. 05.12. | `v2.49.0` | ✅ Erledigt `v2.49.0` |
| **P2 – Chat** | **Emoji-Reaktionen auf Nachrichten (wie WhatsApp)** | Nachricht antippen/lange drücken → Emoji-Leiste, Reaktion unter der Blase; Emoji-Auswahl beim Schreiben. 05.12. | `v2.50.0` | ✅ Erledigt `v2.50.0` |
| **P2 – Chat** | **Geschrieben oder gesprochen erkennbar** | Symbol an der Blase: getippt oder diktiert/gesprochen. 05.12. | `v2.50.0` | ✅ Erledigt `v2.50.0` |
| **P2 – Chat** | **Live-Status „schreibt …“ / „spricht …“** | Tipp-Anzeige und Hinweis bei Diktat oder Sprachaufnahme. 05.12. | `v2.50.0` | ✅ Erledigt `v2.50.0` |
| **P2 – Chat** | **Live-Kamerabilder im Chat** | Foto direkt mit der Kamera aufnehmen und senden; optional HA-Kamera-Schnappschuss. 05.12. | `v2.50.0` | ✅ Erledigt `v2.50.0` |
| **P2 – Design** | **Handy: Reiter in einer Zeile, ein ⋮ pro Kontaktzeile** | Reiter brachen in zwei Zeilen um, Kontaktzeilen hatten vier Knöpfe und schnitten Namen ab. | 05.12. | `v2.50.1` | ✅ Erledigt `v2.50.1` |
| **P1 – Fehler** | **Mini-Fenster: Knöpfe ohne Wirkung** | ✕ schloss den Chat nicht, Auflegen/Stumm wirkungslos (Fehler seit 2.36.0). | 06.12. | `v2.50.2` | ✅ Erledigt `v2.50.2` |
| **P2 – Design** | **Chat-Eingabezeile wie WhatsApp** | + Menü, rundes Feld mit Emoji, Kamera, ein Knopf Mikrofon/Senden. | 06.12. | `v2.50.3` | ✅ Erledigt `v2.50.3` |
| **P2 – Chat** | **Kontextmenü pro Nachricht** | Lange drücken / Rechtsklick: Reaktionen, Antworten, Kopieren, Weiterleiten, Speichern, Info, Löschen; Stufe 2 Bearbeiten/Löschen für alle; Stufe 3 Vorlesen auf Echo, als To-do/Notiz, Übersetzen. | 06.12. | `v2.51.0` | ✅ Erledigt: Stufe 1 `v2.51.0`, Stufe 2 `v2.52.0`, Stufe 3 `v2.53.0` |
| **P2 – Design** | **Chat-Kopfzeile kompakt** | Leerer Block über dem Chat und eigene Titelzeile mit ✕ nahmen viel Platz; jetzt eine Zeile ← Name · verschlüsselt. | 06.12. | `v2.51.1` | ✅ Erledigt `v2.51.1` |
| **P2 – Design** | Einstellungen: „Navigation anpassen“ hinter einen Knopf (Zeile wie Nicht stören/Lautlos, Liste im Dialog) | Maintainer 20.12. | Codex | ✅ Erledigt `v1.0.0-rc.3` |
| **P3 – Tests** | UI-Tests (Chromium): `assertSettingsTab` kennt den Admin-Reiter „Türklingel“ nicht, 4 Einstellungs-Tests scheitern | PR #423 | Codex | ✅ Erledigt `v1.0.0-rc.4` |
| **P1 – Fehler** | Türassistent bricht beim echten Klingeln (Eufy) nach ~1,3 s ab: abgelehntes Talkback-Stopp überdeckte die Ursache | #424 / PR #425 | Codex | ✅ Erledigt `v1.0.0-rc.4` (Gerätetest offen) |
| **P1 – Fehler** | Türassistent (Eufy): Sprechverbindung bricht nach <1 s ab, Ansage abgehackt, Abschluss-Timeout | #426 / PR #427 | Codex | ✅ Erledigt `v1.0.0-rc.5` (Gerätetest offen) |
| **P1 – Fehler** | Türassistent (Eufy): Ansage abgehackt – neuer Audio-Standard + Testdienst ohne Klingeln | #428 / PR #429 | Codex | ✅ Erledigt `v1.0.0-rc.6` (Hörtest offen) |
| **P1 – Fehler** | Türassistent (Eufy): Mitte der Ansage noch abgehackt – Testdienst mit Stellschrauben + 3 Varianten | #430 / PR #431 | Codex | ✅ Erledigt `v1.0.0-rc.7` (Hörtest offen) |
| **P1 – Fehler** | Türassistent (Eufy): neuer Ton-Standard aus Hörtest (Stereo, 16 kbit/s, Vorpuffer 6, Tempo 0,9) | #432 / PR #433 | Codex | ✅ Erledigt `v1.0.0-rc.8` (Feinabstimmung offen) |
| **P2 – Einrichtung** | **Karte automatisch ins Dashboard** | Bei der Installation (und später in den Optionen) fragen, ob die Karte in ein Dashboard soll: Dashboard und Ansicht wählen oder ein eigenes Dashboard „ChatAssistant“ anlegen. Nur Dashboards im UI-Modus. | 06.12. | `v2.54.0` | ✅ Erledigt `v2.54.0` |
| **P2 – Einrichtung** | **Apps per Docker auf anderem Rechner** | `docker/docker-compose.yml` für Telefon, Signal, WAHA plus Wiki-Anleitung. | 06.12. | `v2.54.1` | ✅ Erledigt `v2.54.1` |
| **P2 – Türklingel** | **Overlay auf allen HA-Seiten** | Opt-in pro Gerät startet die Station ohne Karte; Kamera-Fallback (Copilot). | 06.12. | `v2.55.0` | ✅ Erledigt `v2.55.0` |
| **P1 – Türklingel** | **Overlay ohne Karte: frische HA-Daten, Seitenwechsel wie früher** | Review-Befunde zu v2.55.0. | 06.12. | `v2.55.1` | ✅ Erledigt `v2.55.1` |
| **P1 – Einrichtung** | **Eigenes Dashboard /chatassistant verschwand aus der Seitenleiste** | Eigene Seite jetzt /chatassistant-app, entfernt nur eigenes Panel. | 06.12. | `v2.55.2` | ✅ Erledigt `v2.55.2` |
| **P2 – Türklingel** | **Push aufs Handy, wenn keine HA-Seite offen ist** | Pro Profil Companion-App-Ziele, Ereignisbild, Live-Kamera, zeitkritisch, optional „Tür öffnen“ mit Entsperren. | 06.12. | `v2.56.0` | ✅ Erledigt `v2.56.0` |
| **P1 – Messenger** | **Ungelesene Zahlen kamen nach Neuladen zurück, Chat öffnete nicht am Ende** | Lokale Lesemarken ohne Lesebestätigung; Reiter springt zur neuesten Nachricht, Scrollposition übersteht Neubau. | 06.12. | `v2.56.1` | ✅ Erledigt `v2.56.1` |
| **P2 – Messenger** | **Vorlesen: ungelesene Chats und einzelne lange Nachrichten** | Knopf im Kopf und pro Chat, 🔊 an langen Nachrichten; HA-TTS im Browser oder auf Echo/Lautsprecher; danach gelesen. Konzept 06.12. | 06.12. | `v2.57.0` | ✅ Erledigt `v2.57.0` |
| **P3 – Messenger** | **Vorlesen auf Echo/Lautsprecher, Dienst für Automationen, lokale Stimme (Piper)** | Ausgabe-Auswahl im Vorlese-Menü, chatassistant.read_unread, Einstellungen (Grenze, Absender, Stimme). | 06.12. | `v2.58.0` | ✅ Erledigt `v2.58.0` |
| **P2 – Messenger** | **Vorlesen am Handy leichter treffen** | Lange auf eine Nachricht drücken = vorlesen, 🔊 fingergroß (44 px). Wunsch Maintainer 06.12. | 06.12. | `v2.58.1` | ✅ Erledigt `v2.58.1` |
| **P2 – Messenger** | **Langer Druck: Menü Vorlesen + Kopieren** | Kopieren ging mit 2.58.1 am Handy nicht mehr; Menü statt direktem Vorlesen. Wunsch Maintainer 06.12. | 06.12. | `v2.58.2` | ✅ Erledigt `v2.58.2` |
| **P1 – Messenger** | **Vorlesen bricht nach dem ersten Mal sofort ab** | Stiller iOS-Freigabe-Ton löste „ended“ aus und beendete das Vorlesen. Meldung Maintainer 06.12. | 06.12. | `v2.58.3` | ✅ Erledigt `v2.58.3` |
| **P2 – Festnetz** | **Fritz-Ereignisse ohne `line` bei nur einer Leitung** | Gleiches Ereignisformat wie vor den Mehrfachleitungen; Test fritz_unreachable wieder stabil. | 06.12. | `v2.58.4` | ✅ Erledigt `v2.58.4` |
| **P3 – Design** | **Hauskonferenz/Rundruf ohne Symbol auf dem iPhone** | Symbole bei schmaler Breite klein über dem Titel statt ausgeblendet. Meldung Maintainer 06.12. | 06.12. | `v2.58.5` | ✅ Erledigt `v2.58.5` |
| **P1 – Anrufe** | **Anruf überlebt Wechsel WLAN ↔ Mobilnetz** | Heute: „failed“ legt sofort auf, kein ICE-Restart, Server-Gnadenfrist nur 5 s; Companion-App lädt beim URL-Wechsel ggf. neu. Plan: ICE-Restart mit Wiederaufbau-Hinweis, Gnadenfrist 30 s, Netzwechsel-Erkennung. Meldung Maintainer 06.12. | 06.12. | `v2.59.0` | ✅ Erledigt `v2.59.0` |
| **P3 – Design** | **Startseite: „Letztes Protokoll“ ganz nach unten** | Unter Stationen und Freunden statt dazwischen. Wunsch Maintainer 06.12. | 06.12. | `v2.60.0` | ✅ Erledigt `v2.60.0` |
| **P2 – Funktion** | **Transkription testen in den Einstellungen** | Sprechen oder tippen, bis zu 3 Personen umschalten, als Protokoll speichern und auswerten (ws transcript/save_test). Wunsch Maintainer 06.12. | 06.12. | `v2.60.0` | ✅ Erledigt `v2.60.0` |
| **P2 – Funktion** | **Protokoll → Brainstorm** | KI zieht aus dem Protokoll Listen (Aufgaben, Ideen, Einkauf, Termine) mit Kategorie-Vorschlag aus den echten Brainstorm-Kategorien, Fälligkeit, Person, Priorität; Auswahl per Häkchen, dann in einem Rutsch nach Brainstorm (add_idea, Quelle = Protokoll). Plan 06.12.; Merken fragt nach Kategorie (✨ automatisch). | 06.12. | 06.12. | ✅ Erledigt `v2.61.0` |
| **P2 – Verbesserung** | **Brainstorm als Option in der KI-Auswahl** | Statt eigenem Knopf eine Option neben Zusammenfassen/Eigene Frage; unsichere Kategorien → Inbox mit markiertem Auswahlfeld. Wunsch von Maintainer 06.12. | 06.12. | 06.12. | ✅ Erledigt `v2.61.1` |
| **P2 – Bug** | **Geräte-Menü hinter Knopfleiste** | Im Anruf lag das Menü Mikrofon/Kamera/Lautsprecher hinter der „Mehr“-Reihe (feste Höhe, z-index 8 < 10); jetzt über der obersten sichtbaren Leiste. Screenshot Maintainer 06.12. | 06.12. | 06.12. | ✅ Erledigt `v2.61.2` |
| **P3 – Bug** | **Umbenennen-Knopf oval** | Häkchen beim Gerätenamen war oval (allgemeine Knopfregel: min-height 40px + Padding); jetzt 36×36, Feld gleich hoch. Screenshot Maintainer 06.12. | 06.12. | 06.12. | ✅ Erledigt `v2.61.3` |
| **P3 – Funktion** | **Protokoll → Brainstorm automatisch** | Nach jedem gespeicherten Gespräch Vorschläge im Hintergrund erzeugen und per Push „3 Aufgaben gefunden“ melden; Übernehmen erst nach Bestätigung. | 06.12. | – | ✅ Erledigt `v2.72.0` |
| **P3 – Funktion** | **Merken live im Anruf** | Während eines Gesprächs mit Protokoll erkannte Aufgaben/Einkäufe als Chips einblenden, ein Tipp übernimmt sie nach Brainstorm. | 06.12. | – | ❌ Gestrichen (13.12., Maintainer) |
| **P3 – Funktion** | **Wochenrückblick aus Protokollen** | Wöchentliche KI-Zusammenfassung aller Gespräche mit offenen Punkten und Abgleich gegen Brainstorm (was erledigt, was fehlt). | 06.12. | – | ✅ Erledigt `v2.64.0` → C5 |

---

### Geplante Alexa-/Echo-Sprachintegration

**Ziel:** Echo-Geräte können als Sprachoberfläche dienen, ohne dass sie zu einer
zweiten ChatAssistant-Station mit eigenem Live-WebRTC werden.

1. **Alexa Custom Skill als Haupteinstieg**
   - Beispiel: „Alexa, frage ChatAssistant …“ oder „Alexa, erzähle
     ChatAssistant …“.
   - Alexa erkennt die Sprache und übergibt den Intent beziehungsweise den
     erkannten Text an einen authentifizierten ChatAssistant-/HA-Endpunkt.
   - ChatAssistant liefert eine kurze Antwort zurück; Alexa spricht sie aus.
   - Lange Antworten werden kurz bestätigt und anschließend per HA-Push,
     Chat oder Echo-Durchsage ausgeliefert, damit Alexa-Skill-Timeouts nicht
     überschritten werden.
2. **Alexa-Routine für feste Befehle**
   - Zuverlässige Alternative für Aktionen wie „Ruf Wohnzimmer an“, „Türstatus“
     oder „Nicht stören einschalten“.
   - Die Routine ruft Home Assistant beziehungsweise einen eng begrenzten
     Webhook auf; das ist weniger flexibel als der Custom Skill, dafür schnell
     und ohne freie KI-Konversation.
3. **Echo Show / Bild**
   - Nur als spätere, getrennte Etappe prüfen. Ein Anrufbild über eine Alexa
     Kamera-/Display-Schnittstelle oder APL ist etwas anderes als der
     Sprach-Skill und darf nicht mit einem Zugriff auf die Echo-Kamera
     verwechselt werden.

**Technische Grenzen:**

- Amazon stellt den Echo-Mikrofonstream weder für kontinuierliche
  Transkription noch als generischen SIP-/WebRTC-Eingang bereit.
- Ein durchgehendes „Echo mithören lassen“ oder die automatische
  Transkription beliebiger Echo-Gespräche ist damit kein realistisches
  Integrationsziel.
- Amazon Smart-Home-Skills eignen sich für Gerätebefehle, Custom Skills für
  echte Sprachdialoge. Die Begriffe und Berechtigungen müssen getrennt
  behandelt werden.
- Account-Linking, Signaturprüfung, Benutzerzuordnung, Rate Limits,
  Datensparsamkeit und ein zeitlich begrenzter Endpunkt sind verpflichtend.
- Sensible Inhalte und Personenbezug dürfen nicht ungeprüft über Amazon und
  externe KI-Dienste laufen; der produktive Ablauf braucht eine klare
  Einwilligungs- und Datenweg-Anzeige.

---

## 💡 Alleinstellungs-Ideen (15.12.2026)

Ideen, was ChatAssistant einmalig macht. Empfehlung für den Marketingstart: 1 und 6.

| Nr. | Idee | Beschreibung | Status |
| :--- | :--- | :--- | :--- |
| 1 | **Das Haus als Chat-Partner** | Im Familienchat (WhatsApp/Signal/Telegram/Xplora-Uhr) fragen „Ist die Haustür zu?“ oder „Licht im Kinderzimmer aus“, HA antwortet direkt dort | 💡 Idee |
| 2 | **Kinderuhr als Familienmitglied** | „Bin da“ auf der Uhr: Echo begrüßt, Eltern bekommen Meldung im Chat; fehlt sie bis zur erwarteten Zeit, sanfte Rückfrage | ✅ Erledigt `v3.0.0-beta.6` |
| 3 | **Eine Nachricht, der richtige Kanal** | „Sag den Kindern, Essen ist fertig“ landet je nach Anwesenheit und Ruhezeit auf Echo, Uhr, Handy oder Fire TV | 💡 Idee |
| 4 | **Haus-zu-Haus-Netz ausbauen** | Klingel bei Oma klingelt mit durch, gemeinsame Einkaufslisten über Häuser hinweg, Notfall-Knopf für ältere Angehörige | 💡 Idee |
| 5 | **Gesprächsgedächtnis** | Fragen an Protokolle und Chats („Was hat der Handwerker gesagt?“), Termine/Aufgaben auf Wunsch nach Brainstorm oder Kalender. Fragen über alle Protokolle: Antwort mit Verweis auf das Protokoll, nur eigene, ab Werk aus (Yogurt-Recherche 24.12.) | 💡 Idee |
| 6 | **Sprachnachricht ohne Handy** | Am LibreEcho/Assist-Lautsprecher und Wandtablet „Schick Papa eine Sprachnachricht“ → echte Stimme als WhatsApp-/Signal-Sprachnachricht; am normalen Echo nur Text (Amazon gibt keine Tonaufnahme heraus); Antworten liest das Echo vor. Zusätzlich: am normalen Echo gesprochenen Text wahlweise als Sprachnachricht mit Computerstimme senden; empfangene Sprachnachrichten mit echter Stimme am HomePod oder Google-Lautsprecher abspielen (noch zu testen). Zuerst kurzer Versuch, ob wir am LibreEcho an die Aufnahme kommen | 💡 Idee |
| 7 | **Familien-Tagesrückblick** | Abends Zusammenfassung im Chat: wer wann zu Hause war, verpasste Anrufe, offene Uhr-Nachrichten, Klingeln | 💡 Idee |
| 8 | **Alles lokal (Marketing)** | Chats, Anrufe und Protokolle bleiben im eigenen HA – als Verkaufsargument für Familien herausstellen | 💡 Idee |
| 9 | **Freunde-QR: Scanner für alle Browser** | Eingebaute Scan-Bibliothek (z. B. jsQR) als Rückfall ohne BarcodeDetector, damit „QR-Code scannen“ auch auf iPhone/iPad/PC erscheint; zusätzlich Code per Bild-Upload (Foto/Screenshot) einlesen (17.12., Maintainer) | ✅ Erledigt `v3.0.0-beta.4` |
| 10 | **Freunde-QR als Link** | QR-Code enthält einen Link, der beim Freund die HA-App direkt in „Einladung annehmen“ mit vorausgefülltem Code öffnet (iPhone-Kamera reicht) | ✅ Erledigt `v3.0.0-beta.4` |

---

## 🤝 Zweit-Entwickler Codex (seit 08.12.2026)

Aufteilung: Claude plant, baut die Karte, prüft, merged und veröffentlicht. Codex baut Pakete aus Issues (Label `codex`), testet, reviewt und recherchiert – im eigenen Klon, Zweig `codex/<thema>`, Abgabe nur als PR. Regeln: [`AGENTS.md`](AGENTS.md). Karte nur bei Label `karte` (höchstens eines offen). Ruhezeit vor jedem Zug gilt auch für Codex-Merges.

| ID | Priorität | Wann | Aufgabe | Beschreibung | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| C0 | **P1 – Ablauf** | 08.12. | **Codex einrichten** | AGENTS.md, Klon, Labels `codex`/`karte`, Release-Skill prüft offene Codex-PRs | ✅ Erledigt |
| C1 | **P1 – Review** | Zug 1 | **Review seit v2.61.17** | [#1](https://github.com/nukleuz80/ha_chatassistant/issues/1), nur Befunde | ✅ Erledigt `v2.63.4` (Karte); Backend → [#8](https://github.com/nukleuz80/ha_chatassistant/issues/8) |
| C2 | **P1 – Fix** | Zug 1 | **Log-Durchsicht (D4)** | [#2](https://github.com/nukleuz80/ha_chatassistant/issues/2), nur Befunde, keine Fehler | ✅ Erledigt |
| C3 | **P2 – Test** | Zug 1 | **read_aloud-Test stabilisieren** | [#3](https://github.com/nukleuz80/ha_chatassistant/issues/3) | ✅ Erledigt `v2.63.5` |
| C4 | **P2 – Test** | Zug 2 | **UI-Tests mit Bildvergleich (E1h)** | [#4](https://github.com/nukleuz80/ha_chatassistant/issues/4), `tests/ui` | ✅ Erledigt `v2.63.7` |
| C5 | **P3 – Funktion** | Zug 2 | **Wochenrückblick aus Protokollen** | [#5](https://github.com/nukleuz80/ha_chatassistant/issues/5), Backend + Tests, ab Werk aus | ✅ Erledigt `v2.64.0` |
| C6 | **P1 – Recherche** | Zug 2 | **R1–R3 Messenger-Recherche** | [#6](https://github.com/nukleuz80/ha_chatassistant/issues/6), `docs/MESSENGER_FEATURES.md` | ✅ Erledigt `v2.63.6` |
| C7 | **P1 – Datenschutz** | Zug 2 | **Nabu-Casa-URL von Freunden nirgends zeigen/loggen** | [#7](https://github.com/nukleuz80/ha_chatassistant/issues/7), Restprüfung nach v2.35.0 | ✅ Erledigt `v2.63.6` |
| C8 | **P2 – Datenschutz** | Zug 3 | **KI-Auswertung absichern** | Aus dem Codex-Review zu PR #14: Protokolltext nicht ins Debug-Log der Agenten, Agent ohne Werkzeuge (Assist) erzwingen – für Zusammenfassung und Wochenrückblick | ✅ Erledigt `v2.69.0` |
| C9 | **P1 – Türklingel** | Zug 2 | **Klingeln nachvollziehbar machen** | Anlass 09.12. 17:48: kein Anruf, weil keine Station verbunden war; danach nicht prüfbar, ob der Push rausging. Logbuch-Eintrag pro Klingeln (Push gesendet/fehlgeschlagen, Zahl offener Stationen) + Dienst `chatassistant.test_doorbell` | ✅ Erledigt `v2.64.1` |

## 🧭 Marktreife & Messenger-Parität (Plan 06.12.2026)

Ziel: marktreif zum Zug am 11.01.2027 (seit 07.12. Release-Züge statt Feature-Freeze: Änderungen jederzeit als Pre-release, alle zwei Wochen montags stabil, drei Ruhetage vorher nur Fixes), ab 2027 alle bekannten Messenger-Funktionen lokal. Lokal zuerst; Funktionen, die Daten nach außen geben, sind aus, bis man sie einschaltet – dafür ist jeder selbst verantwortlich. Ausführlicher Plan mit Gap-Analyse und Architektur-Vorschlag: [`docs/PLAN_marktreife_messenger.md`](docs/PLAN_marktreife_messenger.md).

| ID | Priorität | Wann | Aufgabe | Beschreibung | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Z1 | **P1 – Release** | 14.12. | **Zug 1 stabil** | Stabil wird der aktuelle Stand (Kandidat `v2.75.1`, Entscheidung Maintainer): G3, Einstellungs-Reiter, Messenger-Funktionen F8–F14, Bronze-Qualität, Dezember-Fixes; Ruhe ab 11.12. | 🔵 Läuft |
| Z2 | **P1 – Release** | 28.12. | **Zug 2 stabil** | Kleine Funktionen nach des Maintainers Wahl (G1 optional), Doku-Schnellstart-Durchlauf, R2-Rest; go2rtc-Abbruch (`v2.63.3`) und Stummschalten (`v2.35.5`) schon geliefert; Ruhe ab 25.12. | 🟡 Geplant |
| Z3 | **P1 – Release** | 11.01.2027 | **Zug 3 stabil + Marketingstart** | Marketing-Paket D18 veröffentlichen, D19 Rückblick, E1 im Zweig; Ruhe ab 08.01. | 🟡 Geplant |
| Z4 | **P2 – Release** | 25.01.2027 | **Zug 4 stabil** | Erste E1-Teile, wenn grün; Ruhe ab 22.01. | 🟡 Geplant |
| D1 | **P1 – Test** | KW50 | **Rote Alttests reparieren** | test_live_archive, privacy_v3, mutes_conf, presence reparieren oder begründet entfernen | ✅ Erledigt (06.12.: Testfehler, alle 127 grün) |
| D1b | **P2 – Test** | KW50 | **Node-Test Chat-E2EE reparieren** | tests/test_chat_e2ee.js erwartet alten _chatDrawerHtml-Aufbau; reparieren oder begründet entfernen | ✅ Erledigt (06.12.: Titel seit v2.51.1 anders, Node-Tests laufen jetzt mit pytest) |
| D2 | **P1 – Fix** | KW50 | **Offene Review-Befunde schließen** | CGNAT-Pufferung, zeitlich begrenzte TURN-Zugangsdaten, remote_provider prüfen | ✅ Erledigt `v2.61.4` (alte Befunde halten; Lücke: abgeholte Signale ungeprüft) |
| D3 | **P1 – Test** | KW50 | **Gerätetest-Runde** | Android/iPhone-App, Firefox, Wandtablet: Anruf, Konferenz, Messenger, Transkription; Befunde als Zeilen; Liste: [`docs/GERAETETEST.md`](docs/GERAETETEST.md) | 🔵 Läuft (bis 13.12.; Checkliste in docs/GERAETETEST.md seit 11.12.) |
| D4 | **P2 – Fix** | KW50 | **Log-Durchsicht echtes HA** | Eine Woche Warnungen der Integration sammeln und beheben | 🔵 Läuft bis 14.12.; zweite Runde 11.12.: Logmeldungen bereinigt (`v2.65.3`) |
| D4b | **P1 – Fix** | KW50 | **Konferenz-Einladung ohne Karte unsichtbar** | Gefunden bei G3: Dialoge und Hinweise der Anruf-Logik landeten auf Seiten ohne Karte im unsichtbaren Slot | ✅ Erledigt `v2.62.2` |
| D5 | **P2 – Fix** | KW50 | **KI-Assistent vorwählen** | Protokoll-Dialog wählt den Standard-Assistenten aus den Optionen vor; tote Assistenten verständlich melden | ✅ Erledigt `v2.61.6` |
| D6 | **P1 – Politur** | KW51 | **Einrichtung von null prüfen** | Neuinstallation im Test-HA, jeden unklaren Schritt umbenennen/erklären | ✅ Erledigt `v2.61.10` |
| D6b | **P2 – Politur** | KW51 | **KI-Assistent in eigenen Optionsschritt** | Auswahl steht heute unter „Fernverbindung“; gehört zu Protokolle/KI (Transkription oder eigener Punkt „KI-Assistent“) | ✅ Erledigt `v2.61.7` |
| D7 | **P2 – Politur** | KW51 | **Übersetzungen vollständig (Backend)** | Fest codierte Texte im Backend übersetzen, Kartenfehler in Systemsprache | ✅ Erledigt `v2.61.8` |
| D7b | **P2 – Politur** | KW51/2027 | **Karte übersetzbar** | Karte (~19.000 Zeilen) ist komplett deutsch ohne Übersetzungssystem; Texte in eine Tabelle DE/EN ziehen, nach hass.locale wählen; Größenordnung mehrere Hundert Texte | ✅ Erledigt `v2.61.9` (rund 1.200 Texte, caT() + Tabelle caEnTexts); Nachzügler vervollständigt `v2.65.4` |
| D8 | **P1 – Datenschutz** | KW51 | **Datenschutz-Schalter erklären** | Alle Funktionen, die Daten nach außen geben: Standard aus, je ein Satz „was verlässt das Haus“ | ✅ Erledigt `v2.61.11` |
| D9 | **P2 – Fix** | KW51 | **Leistung der Karte** | Ladezeit auf Tablet/Handy messen, Chatliste/Galerie entschärfen | ✅ Erledigt `v2.61.12`, `v2.61.13` |
| D10 | **P3 – Politur** | KW51 | **Barrierefreiheit** | Tastatur, Fokus, aria-Labels, Kontraste hell/dunkel | ✅ Erledigt `v2.61.14` |
| D12 | **P1 – Doku** | KW52 | **README neu gliedern** | Was, für wen, drei Kernvorteile, Screenshots, Installation, Datenschutz (DE/EN) | ✅ Erledigt `v2.61.15` |
| D13 | **P2 – Doku** | KW52 | **Wiki aktualisieren** | Messenger, Protokolle, Freunde, Festnetz, Türklingel auf Stand v2.6x | ✅ Erledigt `v2.61.16` |
| D14 | **P2 – Doku** | KW52 | **Screenshots & GIFs** | Hell/dunkel, Handy/Tablet; Videos nur nach Rückfrage | ✅ Erledigt `v2.61.17` |
| D16 | **P2 – Plan** | KW52 | **A0: Modulzuschnitt festlegen** | Zuschnitt für den Umbau (Plan Abschnitt 5) als Dokument | ✅ Erledigt `v2.61.19` |
| D17 | **P1 – Release** | Z1 | **Release-Kandidat** | RC taggen, eine Woche im echten HA beobachten | 🔵 Gehört zu Z1: Kandidat jetzt `v2.75.1` (`v2.62.0` war der erste RC); Version, Beobachtungszeit und offene P1/P2-Befunde vor dem Stabilschalten festhalten |
| D18 | **P1 – Marketing** | KW53 | **Marketing-Paket** | Kurztext, Feature-Liste, „lokal statt Cloud“, Zielorte (Forum, Reddit, simon42, YouTube) | ✅ Erledigt (`docs/marketing.md`, Kopierseite `/local/chatassistant_marketing/`) |
| D19 | **P2 – Plan** | KW53 | **Jahresrückblick & Januar-Plan** | Offenes in den Januar-Plan übernehmen | 🟡 Geplant |
| D21 | **P1 – Test** | KW51 | **CI wieder grün** | Hassfest (after_dependencies, HTML in strings) und 7 fehlschlagende HA-Tests auf main; agent2 #114 | ✅ Erledigt `v2.74.0` |
| Q1 | **P1 – Qualität** | KW51 | **Integration Quality Scale planen** | Stufen Bronze/Silber/Gold/Platin aus https://www.home-assistant.io/docs/quality_scale/ gegen den Code prüfen, `quality_scale.yaml`, Reihenfolge der Umsetzung; Plan durch Codex | 🟠 Bronze-Plan `v2.74.0` (agent2 #122), Gesamtplan Codex #121 (gemergt); Bronze ✅ komplett `v2.75.1`; Silber offen |
| Q2 | **P1 – Qualität** | KW51–KW52 | **Silber-Stufe umsetzen** | 7 offene Silber-Regeln in kleinen Happen: Codex #193 Abdeckung messen, #194 Einstellungs-Doku, #195 Entitäten offline/unbekannt + `PARALLEL_UPDATES`, #196 Fehler in Aktionen, danach Abdeckungs-Pakete; agent2 #197/#198 Entladen, #199 Log bei Ausfall/Wiederkehr, #200–#202 Neuanmeldung je Adapter; Abnahme (yaml, 95-%-Schwelle in CI) durch Claude | 🟠 14.12.: #193–#202 gemergt (`v2.76.0-beta.2`); Abdeckungs-Pakete #211–#216 gemergt, die 6 dabei gefundenen Fehler behoben (`v2.76.0-beta.7`); offen Abnahme |
| Q3 | **P2 – Qualität** | KW51 | **Gold-Stufe beginnen** | Silber-Belege in quality_scale.yaml (#279), Gold-Doku (#280), Entitäten-Kategorien/-Klassen + übersetzte Fehlermeldungen (#281); dazu Backup-Archiv (#282), WAHA gepinnt (#283), Freunde-QR für alle Browser + Bild-Upload + Link (#284) | ✅ Erledigt `v3.0.0-beta.4` (Testabdeckung 95 % offen, #279) |
| X1 | **P2 – Unabhängigkeit** | ab KW1 | **Xplora ohne fremde Integration** | Xplora-Grundfunktionen (Chat lesen/senden/löschen, Sprachnachrichten, Standortverlauf, Schulzeiten/Wecker, Kontakte) direkt in ChatAssistant statt über `xplora_watch`; Plan folgt | 🔵 Idee 14.12. (Maintainer), Plan offen |
| X2 | **P1 – Fehler** | sofort | **Xplora-Sprachnachrichten kommen auf der Uhr an** | Uhr spielt nur AMR, FFmpeg in HA kann kein AMR → Karte wandelt die Aufnahme selbst um (opencore-amr als Worker) | ✅ Erledigt `v2.76.0-beta.8` |
| X3 | **P1 – Funktion** | KW51 | **Xplora: Ungelesen-Zähler und Benachrichtigung** | Zähler im Reiter und je Uhr, Push ans Handy mit Antworten-Knopf, optional Echo-Ansage (Codex #230, PR #232) | ✅ Erledigt `v2.76.0-beta.8` |
| X4 | **P2 – Bedienung** | KW51 | **Xplora: Kurztexte als Pop-up** | Kurztexte nicht mehr fest unter dem Chat, sondern als Pop-up am Nachrichtenfeld (Codex #231, nach #230) | ✅ Erledigt `v2.76.0-beta.9` (PR #234) |
| X5 | **P2 – Bedienung** | KW51 | **Xplora: Banner und Reiter-Signal bei neuer Nachricht** | Banner „Neue Nachricht von …“ öffnet den Chat, Reiter pulsiert, Punkt im Kopf (Codex #233, nach #231) | ✅ Erledigt `v2.76.0-beta.10` (PR #235) |
| X6 | **P2 – Fehler** | KW51 | **Protokolle-Reiter zählt nur neue Protokolle** | Zahl in Klammern verschwand nie (zählte alle); jetzt nur neue seit letztem Öffnen, Lesestand im HA-Profil | ✅ Erledigt `v2.77.0-beta.2` |
| R1 | **P1 – Recherche** | KW51 | **Recherche WhatsApp** | Funktionsliste aus Blog/Hilfe 2024–2026: können wir / Gateway kann / geht nicht | ✅ Erledigt `v2.63.6` → C6, [`docs/MESSENGER_FEATURES.md`](docs/MESSENGER_FEATURES.md) |
| R2 | **P1 – Recherche** | KW51 | **Recherche WAHA-Engines** | WEBJS/NOWEB/GOWS gegen die Liste; Engine-Empfehlung | ✅ Erledigt (13.12., #150): Empfehlung GOWS als Standard, WEBJS/NOWEB als Ausweich; Begründung, Quellen und Testplan in `docs/MESSENGER_FEATURES.md`. Offen: Laufzeitnachweise im Test-HA |
| R3 | **P1 – Recherche** | KW51 | **Recherche Telegram/Signal/Discord/Matrix** | Je eine Spalte in docs/MESSENGER_FEATURES.md | ✅ Erledigt `v2.63.6` → C6 |
| R4 | **P2 – Recherche** | KW52 | **Vergleichbare Projekte** | Beeper/mautrix, Ferdium: Lösungen und Abgrenzung fürs Marketing | ✅ Erledigt (Doku, 10.12.) |
| R5 | **P1 – Recherche** | KW52 | **Lücken bewerten** | Nutzen, Aufwand, Datenschutz, Machbarkeit je Gateway → Prio P1–P4 | ✅ Erledigt (Doku, 10.12.) |
| R6 | **P2 – Recherche** | KW52 | **Backlog aufräumen** | Doppeltes zusammenlegen, Veraltetes schließen | ✅ Erledigt 13.12. (Vorschlag aus docs/BACKLOG_AUFRAEUMEN.md übernommen) |
| E1a | **P1 – Architektur** | Jan 27 | **Build-Schritt für die Karte** | frontend/src + esbuild → eine Datei cards/chatassistant-card.js, Bundle eingecheckt, Test prüft Gleichstand | 🟡 Geplant |
| E1b | **P1 – Architektur** | Jan 27 | **Karte zerlegen (je Klasse eine Version)** | WebRTC, Signalisierung, Transkription, Telefon, Dock, Messenger, Panel, Dialoge, Styles; Verhalten unverändert | 🟡 Geplant |
| E1c | **P1 – Architektur** | Jan 27 | **Fähigkeitsflags Messenger** | MessengerModule.capabilities (reactions, edit, delete_all, typing, polls, location …), Karte blendet danach ein | ✅ Erledigt `v2.68.0` |
| E1d | **P1 – Architektur** | Jan 27 | **Gemeinsames Nachrichtenmodell** | dataclass in messenger/base.py mit Reaktionen, bearbeitet, gelöscht, Antwort, Weiterleitung, Medien, Standort | ✅ Erledigt `v2.68.0` |
| E1e | **P2 – Architektur** | Jan 27 | **session_manager aufteilen** | stations, calls, conference, transcript_manager, remote_link (Komposition) | 🟡 Geplant |
| E1f | **P2 – Architektur** | Jan 27 | **websocket.py nach Bereichen** | ws_calls, ws_transcripts, ws_friends, ws_settings | ✅ Erledigt `v2.76.0-beta.1` |
| E1g | **P3 – Architektur** | Jan 27 | **config_flow aufteilen** | Optionsschritte nach Bereichen, gemeinsame Schemas | 🟡 Geplant |
| E1h | **P2 – Test** | Jan 27 | **UI-Tests ins Repo** | Chromium-Testaufbau nach tests/ui, Node-Tests für Kartenlogik | 🔵 Chromium-Teil erledigt `v2.63.7` (C4, tests/ui); offen: Node-Tests für die in E1b ausgelagerten Kartenmodule |
| F1 | **P1 – Messenger** | 2027 · E2 | **Reaktionen** | Emoji-Reaktionen anzeigen und setzen, soweit das jeweilige Gateway unterstützt | ✅ Erledigt `v2.68.0` |
| F2 | **P1 – Messenger** | 2027 · E2 | **„schreibt …“ & online** | Tipp-Anzeige und online/zuletzt online durchreichen | ✅ Erledigt `v2.68.0` |
| F3 | **P1 – Messenger** | 2027 · E2 | **Bearbeiten** | „bearbeitet“ anzeigen, eigene Nachrichten bearbeiten | ✅ Erledigt `v2.68.0` |
| F4 | **P1 – Messenger** | 2027 · E2 | **Für alle löschen** | Löschen für alle + gelöschte Nachrichten anzeigen | ✅ Erledigt `v2.68.0` |
| F5 | **P1 – Messenger** | 2027 · E2 | **Weiterleiten** | Nativ, soweit unterstützt; zwischen Messengern als neues Senden | ✅ Erledigt `v2.70.0` |
| F6 | **P1 – Messenger** | 2027 · E3 | **Globale Suche** | Über alle Chats und Messenger, Reiter Nachrichten/Medien/Links/Dokumente, Suchwort markiert, Sprung zur Stelle. Einzelchat- und Archivsuche gibt es schon; Abnahme: eine Suche liefert Treffer aus mehreren Chats und Messengern, filtert nach Typ und springt zur Fundstelle | ✅ Erledigt `v2.76.0-beta.2` |
| F7 | **P1 – Messenger** | 2027 · E3 | **Chat-Info-Seite** | Reiter Info, Medien, Dokumente, Links, Mitglieder; Stummschalten, Anpinnen. Abnahme: bündelt vorhandene Galerien, Stummschalten und Anpinnen; Mitglieder dort, wo das Modul sie liefert | ✅ Erledigt `v2.76.0-beta.2` |
| F8 | **P2 – Messenger** | 2027 · E4 | **Emoji-Auswahl** | Emoji-Picker im Eingabefeld | ✅ Erledigt `v2.73.0` |
| F9 | **P2 – Messenger** | 2027 · E4 | **@Erwähnungen** | In Gruppen erwähnen und Erwähnungen hervorheben | ✅ Erledigt `v2.73.0` |
| F10 | **P2 – Messenger** | 2027 · E4 | **Entwürfe** | Entwurf pro Chat behalten | ✅ Erledigt `v2.73.0` |
| F11 | **P2 – Messenger** | 2027 · E4 | **Chatliste filtern** | Ungelesen, Gruppen, Favoriten | ✅ Erledigt `v2.73.0` |
| F12 | **P2 – Messenger** | 2027 · E3 | **Markierte Nachrichten** | Stern setzen, Liste aller markierten (lokal, wo das Netz es nicht kennt) | ✅ Erledigt `v2.74.0` |
| F13 | **P2 – Messenger** | 2027 · E4 | **Linkvorschau** | Beim Senden/Empfangen, lokal abgerufen, abschaltbar | ✅ Erledigt `v2.75.0` |
| F14 | **P2 – Messenger** | 2027 · E5 | **Standort** | Senden/anzeigen, HA-Zonen („bin zu Hause“) | ✅ Erledigt `v2.73.0` |
| F15 | **P3 – Messenger** | 2027 · E5 | **Kontakt teilen** | vCard aus dem Telefonbuch | ✅ Erledigt `v2.76.0-beta.2` |
| F16 | **P3 – Messenger** | 2027 · E5 | **Umfragen** | Erstellen/abstimmen, soweit unterstützt; Discord-Apps dürfen nicht abstimmen | ✅ Erledigt `v2.76.0-beta.2` |
| F17 | **P3 – Messenger** | 2027 · E5 | **Sticker & GIF** | Senden, nicht nur anzeigen | ✅ Erledigt `v2.76.0-beta.2` |
| F18 | **P3 – Messenger** | 2027 · E6 | **Gruppen verwalten** | Mitglieder, Admin, Beschreibung | ✅ Erledigt `v2.76.0-beta.2` |
| F19 | **P3 – Messenger** | 2027 · E6 | **Mehrfachauswahl** | Mehrere Nachrichten löschen/weiterleiten/kopieren | ✅ Erledigt `v3.0.0-beta.9` |
| F20 | **P4 – Messenger** | 2027 · E7 | **Selbstlöschend / einmal ansehen** | Wo das Netz es kann | ✅ Erledigt `v1.1.0-rc.5` (Telegram, Signal; WhatsApp-Gateway kann es nicht) |
| F21 | **P4 – Messenger** | 2027 · E7 | **Status/Stories, Kanäle** | Geringer Nutzen im Smart Home | ✅ Erledigt `v1.1.0-rc.5` (WhatsApp, Telegram; Kanäle als Filter) |
| F22 | **P4 – Messenger** | 2027 · E6 | **Member-Tags & Gruppen-Ereignisse** | WhatsApp-Neuheit Jan. 2026 | ✅ Erledigt `v3.0.0-beta.9`, WhatsApp-Tag berichtigt `v1.1.0-rc.5` |
| F23 | **P4 – Messenger** | 2027 · E7 | **Anrufe über Messenger** | Nur wo lokal machbar | ✅ Erledigt `v1.1.0-rc.5` (anzeigen und ablehnen; annehmen gibt kein Gateway her) |
| G1 | **P2 – Anrufe** | Z2 optional | **Auf allen HA-Seiten erreichbar: Grundlage** | Idee 07.12.: Türklingel-Schalter wird „Auf allen HA-Seiten“ mit Häkchen (Türklingel/Anrufe/Festnetz/Konferenz/Nachrichten), Station ohne Kartenbesuch, Klingelton beim ersten Tippen freischalten. Konzept [`docs/PLAN_ueberall_erreichbar.md`](docs/PLAN_ueberall_erreichbar.md) | ✅ Erledigt `v2.75.2` |
| G2 | **P2 – Anrufe** | 2027 | **Erreichbar: ein Tab übernimmt** | navigator.locks + BroadcastChannel gegen doppeltes Klingeln in mehreren Tabs; Browser-Benachrichtigung und Tab-Titel im Hintergrund | ✅ Erledigt `v2.76.0-beta.1` |
| G3 | **P2 – Anrufe** | 2027 | **Klingel-Overlay wie Türklingel** | Klingelkarte im Dock (_renderRing) für Anruf/Festnetz/Raum, kleine Karte oben rechts (Standard, Maintainer 07.12.), Vollbild pro Gerät wählbar, Schnellantworten, Esc verkleinert, Profilbild der HA-Person als Avatar (pro Gerät abschaltbar); Dialoge/Toasts der Engine auf Seiten ohne Karte sichtbar (Konferenz-Einladung) | ✅ Erledigt `v2.63.0` |
| G4 | **P3 – Anrufe** | 2027 | **Erreichbar: Nachrichten, schlank** | Neue Nachrichten als Toast (optional, Standard aus), Einstellung nur pro Gerät (Maintainer 07.12.), Admin-Schalter, ohne Karte nur Signalisierung laden | ✅ Erledigt `v2.76.0-beta.1` |
| G5 | **P3 – Anrufe** | 2027 | **Bildschirmfreigabe im Anruf** | Idee 08.12.: Bildschirm teilen per getDisplayMedia, Videotrack per replaceTrack (bei reinen Audioanrufen Neuverhandlung prüfen), danach zurück zur Kamera. Teilen nur in Desktop-Browsern, Android/iOS nur ansehen (Knopf dort ausblenden), HTTPS nötig. Raum, Konferenz und Freunde mittesten. Keine eigene Fernsteuerung, höchstens später ein Knopf, der RustDesk o. Ä. öffnet | ✅ Erledigt `v2.71.0` |
| G6 | **P2 – Türklingel** | Zug 3 | **Kamera-Reiter mit Livebild** | Idee Maintainer 09.12.: pro Kamera ein eigener Reiter oben mit Kamerasymbol, der beim Öffnen sofort das Bild zeigt wie das Klingel-Overlay (Standbild sofort, dann live, Tür öffnen bei Klingeln, Akku-Schutz durch Auto-Stopp). Jede Klingel und jede in den Einstellungen hinzugefügte Kamera bekommt automatisch einen Reiter | ✅ Erledigt `v2.65.0` |
| G7 | **P3 – Anrufe** | 2027 | **Fernsteuerung (Remote Desktop)** | Wunsch Maintainer 13.12.: über die Bildschirmfreigabe (G5, `v2.71.0`) hinaus den geteilten Rechner auch bedienen (Maus/Tastatur), z. B. um Familie zu helfen. Ein Browser kann fremde Eingaben nicht ins Betriebssystem einspielen, daher nötig: kleiner Helfer auf dem Ziel-PC (eigenes Tool oder vorhandene Lösung wie RustDesk) oder Gateway für RDP/VNC (z. B. Guacamole-App, per Ingress in der Karte). Plan erstellen, Varianten bewerten | ⏸️ Zurückgestellt (13.12., Maintainer): Plan in [`docs/PLAN_remote_desktop.md`](docs/PLAN_remote_desktop.md), erst nach der Marktreife wieder aufgreifen |
| K1 | **P1 – Mehrwert** | 2027 | **KI-Türassistent („Haus-Sekretärin“)** | Idee 13.12.: Klingelt es und niemand nimmt an (oder auf Knopfdruck „KI übernimmt“), spricht ein lokaler HA-Assist-Agent mit dem Besucher an der Tür (Paket? Wer? Anliegen?), mit Hinweis „Sie sprechen mit einem Assistenten“. Live-Mitschrift + Foto als eine Nachricht in den Familien-Messenger (Telegram/WhatsApp/Signal), Antwort im Chat wird an der Tür vorgelesen, Übernahme ins echte Gespräch jederzeit. Regeln: Paketbote → Ablageort ansagen, Bekannte (Gesichtserkennung/Kalender) → persönlich, Unbekannte → nichts über Anwesenheit verraten. Ab Werk aus, keine Tonaufnahme ohne Hinweis. Baut auf Klingel, Schnellantworten, Transkription, Messenger, Protokolle auf | ✅ Erledigt `v3.0.0-beta.7` |
| D20 | **P2 – Politur** | KW51 | **Einstellungen in Reiter** | Idee 07.12.: Einstellungen der Karte in Reiter Gerät / Anrufe & Ton / Freunde & Remote / Datenschutz (Pillen-Reiter, Pfeiltasten, gemerkt pro Gerät), Admin-Knopf „Einstellungen der Integration“ | ✅ Erledigt `v2.63.0` |
| – | **P2 – Fehler** | Zug 2 | **Türklingel: go2rtc-Livebild nicht nach 8 s abbrechen** | Eufy braucht 6–10 s; HA-Kamera nach 15 s parallel, das erste Bild gewinnt, spätes Bild schaltet noch auf Live | ✅ Erledigt `v2.63.3` |

---

## 🔍 Code-Review v2.0.1 (24.11.2026) – offene Befunde

In v2.0.2 behoben: Optionsdialog, `dnd`-Feld bei der Anmeldung, Absenderprüfung für den Telegram-Türknopf.

| Prio | Befund | Ort | Status |
| :--- | :--- | :--- | :--- |
| **P1 – Sicherheit** | XSS: Absendername und Bild-URL aus Raum-/Remote-Nachrichten unescaped im `innerHTML`; `_escape` maskiert keine Anführungszeichen | `chatassistant-card.js:836, 880, 2960` | ✅ Erledigt (v2.2.0) |
| **P1 – Datenschutz** | Besucherfotos unter `/local/chatassistant/history/` ohne Login abrufbar, Dateiname = Zeitstempel vom Client | `websocket.py:369-399` | ✅ Erledigt (v2.2.0) |
| **P1 – Sicherheit** | Remote-Endpunkt: kein IP-Ban bei falschem Secret, 500 bei Nicht-String-Secret, aktiv auch bei `remote_enabled=False`, Felder unvalidiert | `views.py:26-60` | ✅ Erledigt (v2.2.0) |
| **P1 – Sicherheit** | Fremde Verbindung kann Station abmelden; WS-Befehle vertrauen `sender_id`/`station_id` vom Client; `delete_snapshot` ohne Admin-Prüfung | `session_manager.py:693-725`, `websocket.py` | ✅ Erledigt (v2.2.0) |
| **P1 – Bug** | Hauskonferenz: Feldnamen Server/Karte passen nicht (`peers`/`existing_peers`, `participants`/`participant_count`, Liste/Dict) | `chatassistant-card.js:147, 1259, 1513`, `session_manager.py:744` | ✅ Erledigt (v2.2.0) |
| **P2 – Bug** | ICE-Kandidaten ohne Puffer vor `setRemoteDescription`; beim Rundumruf bleibt `peerId='all'` | `chatassistant-card.js:642, 1344` | ✅ Erledigt (v2.2.0) |
| **P2 – Bug** | Rundumruf: Stationen bleiben „besetzt“; kein Ring-Timeout; `/ca_end` wirkungslos; `_sessions` wächst unbegrenzt | `session_manager.py:1287-1304` | ✅ Erledigt (v2.2.0) |
| **P2 – Bug** | `importlib.reload` aller Module bei jedem Setup (blockierend, verschluckt Fehler) | `__init__.py:26-51` | ✅ Erledigt (v2.2.0) |
| **P2 – Bug** | ~~Unload räumt Messenger-Listener und Stationen nicht ab~~ (v2.1.0/v2.1.1) | `__init__.py:118`, `session_manager.py:230-473` | ✅ Erledigt |
| **P2 – Bug** | Karte ohne `disconnectedCallback`; nach HA-Neustart keine Neuanmeldung | `chatassistant-card.js` | ✅ Erledigt (v2.2.0) |
| **P2 – Bug** | Room-Client: Reconnect-Schleife durch altes `onclose` | `chatassistant-card.js:326, 419` | ✅ Erledigt (v2.2.0) |
| **P3 – Bug** | Services ohne Schema, Service `call` ohne Funktion | `__init__.py:79-110` | ✅ Erledigt (v2.2.0) |
| **P3 – Hygiene** | `sync_to_ha.sh` löscht Besucherfotos (`--delete` ohne `--exclude=history`) und überschreibt deployte `const.py` | `sync_to_ha.sh:6-7` | ✅ Erledigt (v2.2.0) |
| **P3 – Standard** | Übersetzungen (en.json ohne `options`, deutsche Quelle, fest codierte Texte), `except: pass`, keine HA-Exceptions, `sw_version` fest, Klingel-Sensor mit `CONNECTIVITY`, Transkript in Attributen, manifest (`codeowners`, URLs, `dependencies`), ungefragter Import-Flow, feste Farben, Karte nicht per Integration ausgeliefert, tote `cards/modules` | diverse | ✅ Erledigt (v2.2.0: en.json-Optionen, Exceptions, sw_version, Geräteklasse, Transkript, Manifest, Import-Flow; v2.7.0: `except: pass`, `cards/modules`; v2.8.1: Karte per Integration; v2.19.1: feste Farben → Theme-Variablen) |

| **P2 – Bug** | Asymmetrischer Modus im CGNAT-Fall: erreichbare Seite puffert nur nach gescheitertem Versand, ohne `remote_url` keine Partner-Station; HTTP-Fehler (502/530) werden nicht gepuffert | `session_manager.py` (`async_send_to_remote`, `sync_remote_station`) | ✅ Erledigt (v2.7.0) |
| **P2 – Sicherheit** | TURN-Zugangsdaten statisch und an jeden angemeldeten Nutzer; besser zeitlich begrenzte Credentials (coturn `use-auth-secret`) | `websocket.py:91`, `session_manager.py` (`get_ice_servers`) | ✅ Erledigt (v2.7.0) |
| **P2 – Sicherheit** | **Sicherheitsnummer vergleichen** | Schlüssel-Fingerabdruck (Direktchat-ECDH + DTLS-Fingerprint im Anruf) als Ziffern/QR auf beiden Geräten anzeigen und abgleichen; Warnung, wenn sich der Schlüssel eines Kontakts ändert. Schützt gegen Schlüsseltausch über den HA-Server | – | 🆕 Neu (13.12.) |
| **P2 – Sicherheit** | **Backup-Plattform (`backup.py`)** | `async_pre_backup`: Archiv-SQLite (WAL) per Checkpoint abschließen und Schreiben kurz anhalten, Stores speichern; `async_post_backup` gibt frei. Sonst kann ein HA-Backup eine halbe Archivdatei enthalten. Test: Backup während laufendem Import | – | ✅ Erledigt (13.12.) |
| **P2 – Sicherheit** | **Geräteschlüssel sichern/übertragen** | Privater Chat-Schlüssel liegt nur im Browser; bei strengem E2EE sind die Verläufe nach Browser-Reset/neuem Handy unlesbar, auch mit HA-Backup. Export als Datei, mit Passwort verschlüsselt (wie HA-Notfallkit), Import auf neuem Gerät; Hinweis beim Einschalten von strengem E2EE | – | 🆕 Neu (13.12.) |
| **P3 – Standard** | `remote_provider` vom Partner ungeprüft übernommen; ungenutzte Importe; `cards/` landet im Deploy; Commits unter `root` statt Repo-Identität | `session_manager.py`, `config_flow.py`, `sync_to_ha.sh` | ✅ Erledigt (v2.7.0; `cards/` war schon ausgenommen) |
| **P2 – Funktion** | Xplora: Uhr-Aktionen, Nachrichten löschen, Emojis/Videos, Zonen/XCoins, Zeitplan-Sammelaktionen, Automations-Auslöser (live in HA gebaut, gesichert in PR #74) | `websocket_xplora.py`, `xplora-chat.js`, `automation_context.py` | ✅ Erledigt `v2.66.0` |
| **P3 – Design** | Pulsierende Knöpfe bei ungelesenen Nachrichten und verpassten Anrufen, einheitliche Knopffarbe (#63, PR #67) | `chatassistant-card.js` | ✅ Erledigt `v2.67.0` |
| **P2 – Fehler** | Xplora: eigene Kurztexte gingen verloren (nur im Browser gespeichert); jetzt im HA-Benutzerprofil, geräteübergreifend, alte Texte werden übernommen | `chatassistant-card.js` | ✅ Erledigt `v2.74.1` |
| **P2 – Fehler** | Xplora: Uhr aus, Karte zeigte trotzdem online und alten Akkustand (Issue #222; Integration-Fix im Fork v1.6.1-beta.3) | `xplora-chat.js`, `websocket_xplora.py` | ✅ Erledigt `v2.76.0-beta.5` |
| **P3 – Verbesserung** | Xplora: Ladestatus in Kopfzeile und Statistik; Cloud meldet bei X6S nie „lädt“, Integration leitet ihn aus dem Akkuverlauf ab (Fork v1.6.1-beta.4) | `xplora-chat.js`, `websocket_xplora.py` | ✅ Erledigt `v2.76.0-beta.6` |
| **P2 – Release** | Community-Start als `v1.0.0` am 01.01.2027: `beta` → `main` (ersetzt den früheren Plan mit `v3.0.0`) | `README.md`, `README_de.md`, `manifest.json` | 🔲 Offen |
| **P2 – Fehler** | Türklingel Eufy: kein Bild nach abgerissener Verbindung zur Eufy-App oder hängendem P2P-Stream (14.12.); laufenden Stream mitnutzen, hängenden neu starten, Eufy-Integration einmal neu laden (#157, #158) | `doorbell.py` | ✅ Erledigt `v2.75.4` |
| **P2 – Fehler** | Türklingel-Ansicht: Standbild sieht live aus (Poster lädt alle 1,8 s neu), Video startet auf dem Gerät nicht, obwohl go2rtc liefert (14.12.); Standbild klar kennzeichnen, Diagnose am Player, Ursache beheben (#159, #160) | Karte | ✅ Erledigt `v2.75.5` |
| **P2 – Verbesserung** | Reiter „Telefon“: Zahl verpasster Festnetz-Anrufe am Hörersymbol und Hervorhebung wie beim Xplora-Reiter; Lesestand im HA-Profil, Öffnen setzt zurück (16.12., Maintainer) | Karte | ✅ Erledigt `v2.77.0-beta.6` |
| **P3 – Idee** | Konzept: Lautstärke der Echo-Ansagen in den Einstellungen, zeitgesteuert (tagsüber z. B. 6/10, ab 18 Uhr stündlich leiser bis zur Ruhezeit, nie unhörbar) – Konzept durch Codex (16.12., Maintainer) | Ansagen | ✅ Erledigt `v3.0.0-beta.1` |
| **P2 – Fehler** | Mikrofon & Ton: Pegelbalken am iPhone ohne Ausschlag, Bild läuft (16.12., Maintainer) | Karte | ✅ Erledigt `v2.75.8` |
| **P2 – Fehler** | Signal gekoppelt, aber keine Chats/Kontakte; neuer Chat nur per Nummer (16.12., Maintainer) | Integration + Karte | ✅ Erledigt `v2.75.9` |
| **P2 – Fehler** | Signal-Kontaktauswahl zeigt auch Kontakte ohne Signal (16.12., Maintainer) | Integration | ✅ Erledigt `v2.75.10` |
| **P2 – Fehler** | Kontaktauswahl blendete Signal-Kontakte ohne bekannte Kennung aus (16.12., Maintainer) | Integration | ✅ Erledigt `v2.75.11` |
| **P2 – Fehler** | Signal-Kontakte ohne Profilbild (16.12., Maintainer) | Integration + Karte | ✅ Erledigt `v2.75.12` |
| **P3 – Oberfläche** | Reiter „Start“ heißt „Chat“ (16.12., Maintainer) | Karte | ✅ Erledigt `v2.78.0-beta.2` |
| **P2 – Funktion** | Station automatisch anmelden, sobald eine HA-Seite geöffnet wird (einstellbar) – Codex #238, Start ab 19.12. (16.12., Maintainer) | Integration + Karte | ✅ Erledigt `v3.0.0-beta.1` |
| **P2 – Funktion** | Echo-Lautstärke Stufe 2: Ausnahmen je Ansageart und eigene Werte je Echo – Codex #258 (17.12.) | Integration | ✅ Erledigt `v3.0.0-beta.2` |
| **P3 – Oberfläche** | Bildschirmfreigabe auf Geräten ohne Unterstützung (HA-App, iPhone, Handy): Knopf ausgegraut statt versteckt, Hinweis beim Drüberfahren, Pop-up beim Antippen mit Grund (17.12., Maintainer) | Karte | ✅ Erledigt `v3.0.0-beta.3` |
| **P2 – Doku** | Doku: Bildschirmfreigabe je Gerät, Aufruf nach Erfahrungswerten, ungetestete Funktionen als experimentell kennzeichnen (17.12., Maintainer) | Doku | ✅ Erledigt `v3.0.0-beta.3` |
| **P1 – Fehler** | Review 3.0.0-beta: entzogene Bildschirmfreigabe wirkte in offenen Karten weiter, fehlende Sprechpause, Name passiver Stationen, Rundruf zählte passive Stationen – Codex #261–#265 (17.12.) | Integration + Karte | ✅ Erledigt `v3.0.0-beta.2` |
| **P2 – Fehler** | G1 beendete die Station beim Ausschalten auf Seiten ohne Karte nicht; WhatsApp-Umfragen nach Neustart fehlten – Codex #250/#247 (17.12.) | Integration + Karte | ✅ Erledigt `v3.0.0-beta.2` |
| **P2 – Funktion** | Bildschirmfreigabe konfigurierbar (an/aus, wer darf, Qualität, Ton) – Codex #239, ab 19.12. nach #238 (16.12., Maintainer) | Integration + Karte | ✅ Erledigt `v2.78.0-beta.3` |
| **P1 – Fehler** | Klingel-Pop-up: „Tür öffnen“ tat nichts, Abfrage lag hinter dem Pop-up und verwarf die Bestätigung nach „Schließen“ (16.12., Maintainer) | Karte | ✅ Erledigt `v2.75.7` |
| **P2 – Fehler** | Xplora „Anrufen“ → „Telefon-App auf diesem Gerät“ tat in der Companion-App nichts (16.12., Maintainer) | Karte | ✅ Erledigt `v2.75.6` |
---

## 🚀 Detaillierte Feature-Spezifikationen

### 1. Türöffner-Relais & Quick Actions (P1)
* **Ziel:** Der Nutzer muss während eines Video- oder Audio-Telefonats nicht das Gespräch verlassen, um die Tür zu öffnen.
* **Funktionsumfang:**
  * Prominenter Aktions-Button in der aktiven Anrufer-Leiste (z. B. Schlüssel-/Tür-Symbol).
  * Konfigurierbare Ziel-Entität in der Card-Konfiguration (`lock.*`, `switch.*`, `button.*`).
  * Konfigurierbare Auto-Schließung / Impulsdauer (z. B. Summer für 3–5 Sekunden).
  * Optionaler PIN-Schutz oder Bestätigungsdialog gegen versehentliches Antippen.
  * Visuelles Feedback („Tür entriegelt ✓“) direkt im Stream.
* **Akzeptanzkriterien:**
  - [ ] Klick auf Türöffner ruft den passenden HA-Service (`lock.unlock`, `switch.turn_on`, `button.press`) auf.
  - [ ] Taste ist während aktiver P2P-Sitzung sofort bedienbar.
  - [ ] Statusanzeige meldet Erfolg oder Fehler optisch zurück.

---

### 2. Vordefinierte Schnellantworten / Pre-recorded TTS (P1)
* **Ziel:** Schnelle Reaktion auf Paketboten oder Besucher ohne zwingende Annahme des Vollbild-Gesprächs.
* **Funktionsumfang:**
  * Auswahl von vordefinierten Schnellantworten im Klingel-Modal („Mutual Consent“-Dialog) oder während des Anrufs:
    * 📦 *„Bitte legen Sie das Paket vor die Tür.“*
    * ⏳ *„Einen Moment bitte, ich komme gleich.“*
    * 🚫 *„Wir haben gerade keine Zeit, bitte versuchen Sie es später.“*
  * Ausgabe über Home Assistant TTS (`tts.speak` bzw. konfigurierten `media_player` der Außen-/Gegenstation).
  * Frei anpassbare Textvorlagen in den Optionen.
* **Akzeptanzkriterien:**
  - [ ] Klick auf Schnellantwort sendet Text an TTS-Dienst der Gegenstation.
  - [ ] Klingelmodus wird nach Ansage sauber beendet oder weitergeführt.

---

### 3. Rufgruppen & Paralleles Klingeln (Simultaneous Ringing) (P1)
* **Ziel:** Eingehende Anrufe signalisieren auf allen Tablets im Haus gleichzeitig; die erste annehmende Station verbindet sich.
* **Funktionsumfang:**
  * Broadcast-Anrufmodus: Anruf geht an eine Gruppe von Stationen (`all` oder konfigurierte Stationsliste).
  * Alle Zielstationen spielen zeitgleich das Klingelzeichen ab und zeigen das Zustimmungs-Popup.
  * Sobald Station A auf `[Annehmen]` klickt, sendet der Signaling-Server ein Abbruch-Signal (`call_claimed_by_peer`) an alle übrigen Stationen.
  * Die übrigen Stationen stoppen das Klingeln und zeigen kurz den Hinweis: *„Anruf von [Station A] entgegengenommen“*.
* **Akzeptanzkriterien:**
  - [ ] Kein Deadlock oder doppelte Verbindung.
  - [ ] Sofortiger Stopp des Klingeltons auf nicht angenommenen Geräten.

---

### 4. Klingel-Historie mit automatischem Schnappschuss (P2)
* **Ziel:** Lückenlose Nachvollziehbarkeit aller Rufe (inklusive verpasster Besucher) mit lokalem Bildnachweis.
* **Funktionsumfang:**
  * Automatisches Triggern eines Schnappschusses bei Beginn jedes Videoanrufs.
  * Lokale Speicherung unter `/config/www/chatassistant/history/snap_<timestamp>.jpg`.
  * Eigener Reiter in der Lovelace-Card: „📜 Verlauf“ mit Thumbnails und Vollbild-Modal (Lightbox).
  * Unterscheidung nach: *Angenommen*, *Verpasst*, *Abgelehnt*, *Schnellantwort* mit Zeitstempel und Thumbnail.
  * Automatische Begrenzung auf maximal 50 Schnappschüsse (Auto-Pruning).
* **Akzeptanzkriterien:**
  - [x] DSGVO-konforme, 100 % lokale Speicherung im Home Assistant Speicher (`/local/chatassistant/history/`).
  - [x] Lösch- und Bereinigungsfunktion im Vollbild-Modal sowie Verlauf-Leeren.

---

### 5. Mobile Companion Push-Aufweckung (P2)
* **Ziel:** Auch unterwegs auf dem Smartphone sofort über eingehende Rufe informiert werden und beitreten können.
* **Funktionsumfang:**
  * Versand einer High-Priority Notification an die Home Assistant Companion App.
  * Actionable Notification mit Buttons: `[Mit Video annehmen]`, `[Nur Audio]`, `[Schnellantwort: Paket ablegen]`, `[Ablehnen]`.
  * Direkt-Sprung ins ChatAssistant Dashboard via Deep-Link (`/chatassistant/home`).
* **Akzeptanzkriterien:**
  - [ ] Klingelton auf Smartphone bei Anruf.
  - [ ] Bild-Vorschau in der Notification.

---

### 6. „Bitte nicht stören“ (DND) & Ruhezeiten (P3)
* **Ziel:** Gezieltes Stummschalten einzelner Stationen (z. B. Schlafzimmer, Kinderzimmer).
* **Funktionsumfang:**
  * `switch.chatassistant_<station_id>_dnd` Entität in Home Assistant.
  * Zeitpläne über Home Assistant Automations (z. B. DND täglich von 20:00 bis 07:00 Uhr).
  * Optische Anzeige eines Mond-/Mute-Icons auf der stummgeschalteten Station.
* **Akzeptanzkriterien:**
  - [ ] Anrufe an DND-Stationen klingeln nicht akustisch, können aber optional stumm visualisiert werden.

---

### 7. Erweiterte Audio-DSP-Kalibrierung (P3)
* **Ziel:** Perfekte Sprachverständlichkeit ohne Rückkopplungen auf günstigen Wandtablets.
* **Funktionsumfang:**
  * Feinjustierung der WebRTC MediaStream-Constraints (`echoCancellation`, `noiseSuppression`, `autoGainControl`).
  * Individueller Mikrofonpegel- und Gain-Schieberegler in den Card-Einstellungen.
  * Test-Schleife (Loopback-Test) zum Einpegeln der Station.

---

### 8. Mehrteilnehmer-Konferenz & KI-Zusammenfassung (P4)
* **Ziel:** Ausbau von 1:1 P2P zu Multi-Party-Hauskonferenzen sowie smarte Auswertung verpasster Anrufe.
* **Funktionsumfang:**
  * Full-Mesh WebRTC oder selektiver Forwarding-Modus für Konferenzen (3–6 Teilnehmer).
  * Lokale Transkriptions-Zusammenfassung mit HA Assist / Ollama: *„Paketbote war um 14:12 da und hat gemeldet, dass er die Sendung in der Garage hinterlegt hat.“*
---

### 9. Messenger Chat-Bridges: Telegram, WhatsApp & Signal (P1 & P2)
* **Ziel:** ChatAssistant-Nachrichten nahtlos bidirektional mit externen Messengern austauschen.
* **Telegram Bridge (P1 – Nächster Umsetzungsschritt):**
  * Direkte Nutzung der bereits in Home Assistant aktiven `telegram_bot`-Integration.
  * Eingehend: Telegram-Nachrichten triggern den SessionManager und werden im Chat-Drawer der aktiven Stationen mit blauem Telegram-Badge visualisiert.
  * Ausgehend: Im Chat-Drawer verfasste Nachrichten werden direkt an die konfigurierte `chat_id` versendet.
* **WhatsApp Bridge (P2):**
  * Anbindung über ein leichtgewichtiges lokales Web-Gateway (Baileys / `whatsapp-http-api`) via QR-Code Pairing (normale Handynummer) oder optional Meta Cloud API.
  * Eingehender und ausgehender Empfang von Text, Fotos und Sprachnachrichten.
* **Signal Bridge (P2):**
  * E2EE-Signal-Austausch über die `signal-cli-rest-api` Schnittstelle.

---

### 10. WashData / AI-Session Design- & Layout-System (P1)
* **Design-Vorgabe:** Konsequente Anwendung des modernen, hochfunktionalen Designs aus `ha_washdata` und `agent_sessions`.
* **Kernbestandteile:**
  * **Modulare Layout-Modi:** Umschaltbar zwischen `tile` (kompakte Kachel), `detail` (reichhaltige Übersicht mit Tabs & Verlauf) und `panel` (Großansicht).
  * **Visuelle Ästhetik:** Dezente Glasmorphismus-Flächen (`rgba(255, 255, 255, 0.04)`), 1px Rahmen (`rgba(255, 255, 255, 0.08)`), runde Badge-Pills für Status und Rollen.
  * **Dashboard-Standard:** Volle Harmonisierung mit `custom:bubble-card` und Pro Cards (`custom:*-card-pro`) gemäß AGENTS.md.

---

### 11. Multi-Provider Remote-Federation: Nabu Casa, Cloudflare Tunnels & Tailscale (P3)
* **Ziel:** Maximale Flexibilität bei Remote-Verbindungen zwischen zwei unabhängigen Home Assistant Instanzen – egal welche Zugangsmethode auf welcher Seite verwendet wird (Nabu Casa ↔ Cloudflare, Nabu Casa ↔ Tailscale, Cloudflare ↔ Tailscale, etc.).
* **Architektur & Funktionsumfang:**
  * **Anbieter-Agnostisches Signaling:** ChatAssistant trennt strikt zwischen Signalisierung (`/api/chatassistant/remote_signal`) und direktem P2P-WebRTC-Medienstrom (Audio/Video).
  * **Cloudflare Tunnel & Zero Trust Support:**
    * Unterstützung benutzerdefinierter Domänen (`https://ha.meinedomain.de`).
    * Dokumentation und Header-Pass-Through für Cloudflare Zero Trust Access (Bypass-Regeln für `/api/chatassistant/*`).
  * **Tailscale Funnel & Node Sharing Integration:**
    * Unterstützung von öffentlich gerouteten Tailscale Funnel URLs (`https://<node>.<tailnet>.ts.net`) ohne Portweiterleitung.
    * Unterstützung von direktem internem Routing via Tailscale MagicDNS (`http://<node>.<tailnet>.ts.net:8123`) oder Tailscale IP (`100.x.y.z`), wenn beide Instanzen im selben Tailnet oder per Node Sharing verknüpft sind.
  * **Auto-Detection im Options Flow:**
    * Intelligente Erkennung der aktiven externen Schnittstelle (Nabu Casa Cloud URL, Cloudflare Hostname oder Tailscale Funnel) mit automatischer Vorausfüllung im Konfigurationsdialog.
  * **Integrierter TURN-Relay-Fallback:**
    * Automatischer Relay-Fallback für restriktive Firmennetzwerke oder Mobilfunk mit Symmetric NAT / CGNAT, falls direktes P2P-Hole-Punching über STUN scheitert.
  * **Asymmetrischer Handshake (One-Way Reachable):**
    * Unterstützung für Konstellationen, bei denen nur eine Instanz öffentlich erreichbar ist (z. B. Instanz A auf Nabu Casa, Instanz B rein privat hinter CGNAT ohne Funnel): Instanz B pollt oder hält eine persistente WebSocket-Verbindung zu Instanz A aufrecht.

### 12. Freundesliste für externe Gesprächspartner (P2)
* **Ziel:** Wer schon einmal extern gesprochen hat (Nabu-Casa-Partner oder Raum-Code), lässt sich als Freund speichern und danach mit einem Tipp wieder anrufen, ohne URL, Geheimnis oder Raum-Code neu auszutauschen.
* **Hinzufügen:**
  * Im Verlauf und im Reiter Protokolle bei externen Gesprächen der Knopf „⭐ Als Freund hinzufügen“; Name wird vorgeschlagen (der Anzeigename des Partners, z. B. „Wohnzimmer (Alex)“) und ist änderbar.
  * Zusätzlich manuell: Einladungslink oder QR-Code erzeugen, den der andere öffnet.
* **Freundschaftsanfrage statt einseitig:** Der andere bekommt „Alex möchte dich als Freund speichern – annehmen?“. Erst wenn beide annehmen, wird ein eigenes Geheimnis pro Freund vereinbart. So kann niemand mit einem alten Raum-Code oder einem kopierten Link später einfach anrufen.
* **Arten von Freunden:**
  * **Nabu-Casa-/Remote-Partner:** heute genau einer in den Optionen; künftig beliebig viele, jeder mit eigener URL und eigenem Geheimnis. Der bisherige Partner wird beim Update automatisch der erste Freund.
  * **Raum-Freund:** statt zufälligem Raum-Code ein dauerhafter, privater Raumschlüssel nur für dieses Paar (über den bestehenden Vermittler).
  * Messenger-Kontakte (Telegram, WhatsApp, Signal, Matrix) bleiben im Reiter Chats; dort höchstens ein Stern zum Anheften.
* **Anzeige:** Bereich „Freunde“ auf der Startseite im WashData-Stil: Avatar/Emoji, Name, online/abwesend (Remote: kurzer Ping, Raum: Anwesenheit am Vermittler), zuletzt gesprochen; Knöpfe Anruf, Video, Chat. Eingehender Anruf zeigt den gespeicherten Freundesnamen, Echo-Ansage nutzt ihn ebenfalls.
* **Persönlich oder gemeinsam (entschieden 02.12.):** Jeder HA-Benutzer hat **eigene Freunde**; beim Hinzufügen wählt er „Nur für mich“ oder „Gemeinsame Kontakte“ (für alle im Haus). Persönliche Freunde sieht nur dieser Benutzer – auf jedem Gerät, an dem er angemeldet ist; gemeinsame sehen alle. Ein persönlicher Freund lässt sich später in die gemeinsamen Kontakte verschieben.
* **Anrufe an persönliche Freunde:** Ruft ein persönlicher Freund an, klingelt es nur an den Geräten dieses Benutzers (Echo-Ansage entsprechend nur, wenn gewünscht); gemeinsame Kontakte klingeln wie bisher überall bzw. am gewählten Ziel.
* **Speicher & Rechte:** In `.storage/chatassistant.friends` (Store) mit Besitzer (HA-Benutzer-ID) oder „gemeinsam“; der Server gibt jedem nur seine und die gemeinsamen Einträge. Eigene Freunde verwaltet jeder selbst; gemeinsame Kontakte darf jeder hinzufügen, Umbenennen, Entfernen und Blockieren dort nur Administratoren (Option „Jeder darf verwalten“). Blockierte Freunde werden am Server abgewiesen.
* **Hauskonferenz (entschieden 02.12.):** Freunde lassen sich in eine laufende Hauskonferenz einladen („➕ Freund einladen“); sie erscheinen als eigene Kachel, mit Chat, Medien und Mitschreiben (Zustimmung wie beim Raum-Partner). Technisch: Remote-Freund über die bestehende Remote-Signalisierung, Raum-Freund über seinen festen Raumschlüssel; die Konferenz-Weiterleitung im Haus bindet ihn wie eine weitere Station ein. Persönliche Freunde darf nur ihr Besitzer einladen.
* **Etappen:** (1) mehrere Remote-Partner + Freundesliste (persönlich/gemeinsam) + Hinzufügen aus dem Verlauf, (2) Raum-Freunde mit Freundschaftsanfrage und dauerhaftem Schlüssel, (3) Freunde in die Hauskonferenz einladen, (4) Einladungslink/QR.

### Familiengruppe und Live-Übersetzung (1.0.0, experimentell)

| Prio | Funktion | Ort | Status |
| :--- | :--- | :--- | :--- |
| **P1 – Funktion** | Familiengruppe (#439): Brücke verbindet 2–8 Chats aus verschiedenen Messengern, Reiter je Brücke (20.12., Maintainer) | Integration + Karte | 🧪 Test `1.0.0-rc.9` |
| **P1 – Datenschutz** | Familiengruppe: Beitritt nur mit Zustimmung – Einladung mit Name, Gruppe und Mitgliedern im jeweiligen Messenger, Ja/Nein, 7 Tage gültig, Austritt jederzeit; vorher kein Spiegeln – Codex #446 (21.12., Maintainer) | Integration + Karte | 🧪 Test `1.0.0-rc.9` |
| **P1 – Funktion** | Live-Übersetzung im Chat (#440 erweitert): Haussprache (Standard: Sprache von HA), fremdsprachige Nachrichten werden über eine KI-Aufgabe automatisch übersetzt und unter dem Original gezeigt; Menü „Übersetzen“/„Original anzeigen“; Antwort per Knopf in die Sprache des Chats übersetzen (21.12., Maintainer) | Integration + Karte | 🧪 Test `1.0.0-rc.9` |
| **P1 – Funktion** | Untertitel im Anruf live übersetzen (#440): fremdsprachige Zeilen des Gegenübers zusätzlich in der Haussprache, Protokoll behält das Gesagte | Karte | 🧪 Test `1.0.0-rc.9` |
| **P1 – Funktion** | Live-Übersetzung pro Chat ausschaltbar (#447, Wunsch Jan 21.12.) | Integration + Karte | 🧪 Test `1.0.0-rc.9` |
| **P1 – Fehler** | Türassistent: „hier ist Tom“ → Paketfrage, „hier“ war Paket-Stichwort (#449) | Integration | 🧪 Test `1.0.0-rc.9` |
| **P1 – Doku** | Türassistent, Familiengruppe, Übersetzung als experimentell gekennzeichnet (#450) | Optionen + Karte + README | ✅ Erledigt `v1.0.0-rc.9` |
| **P2 – Design** | Xplora-Ansicht: Uhrauswahl, Aktualisieren, Anrufen und Integration-Link in einer Zeile, schmal nur Symbole (Jan 21.12.) | Karte | 🧪 Test `1.0.0-rc.10` |
| **P2 – Funktion** | Ankunft zu Hause: Ferien und Feiertage je Bundesland berücksichtigen, Formular mit Kurzbeschreibung, Gruppen und HA-Feldern (Jan 21.12.) | Integration + Karte | 🧪 Test `1.0.0-rc.10` |
| **P2 – Design** | Klingel-Popup und Klingel-Ansichten im normalen HA-Grunddesign statt iPhone-Stil; Funktionen bleiben (Jan 21.12., #456) | Karte | 🧪 Test `1.0.0-rc.11` |
| **P1 – Fehler** | Türöffner-Knopf fehlt in der Kamera-Ansicht bei autonomem Türassistenten (#458) | Integration | 🧪 Test `1.0.0-rc.12` |
| **P1 – Fehler** | Sprechen und Kurztexte fehlen in der Kamera-Ansicht bei Eufy-Klingel mit Türassistent (#459) | Integration/Karte | 🧪 Test `1.0.0-rc.12` |
| **P1 – Fehler** | Zuhören an der Eufy-Klingel ohne Ton (Integration liefert nur Video) (#462) | Integration/Karte | 🧪 Test `1.0.0-rc.13` |
| **P1 – Fehler** | Türansage am Anfang abgeschnitten („Komme gleich“ → „gleich“) (#463) | Integration | 🧪 Test `1.0.0-rc.13` |
| **P3 – Idee** | Babyphone lokal mit Weinerkennung (YAMNet mitgeliefert, Frigate optional) (#441) | Integration/Karte | ✅ Erledigt `v1.0.0-rc.14` |
| **P2 – Wichtig** | Babyphone: Weinerkennung verbessern (Atempausen, Klassen, Vorfilter-Schwelle, Messung) (#471) | Karte/Integration | ✅ Erledigt `v1.0.0-rc.15` |
| **P2 – Wichtig** | Babyphone: eigener Wein-Klassifikator auf YAMNet-Embeddings (nach #471) (#472) | Karte/Integration | ✅ Erledigt `v1.0.0-rc.16` |
| **P2 – Wichtig** | Babyphone: Mikrofon ohne Sprachfilter (NS/AGC/AEC aus) + Ruhepegel einmessen (#474) | Karte | ✅ Erledigt `v1.0.0-rc.16` |
| **P2 – Wichtig** | Babyphone: Nachtrainieren mit eigenen Rückmeldungen (Stimmt/Fehlalarm/übersehen, nur Embeddings, lokal in HA) – nach #472 (#475) | Integration + Karte | ✅ Erledigt `v1.0.0-rc.17` |
| **P2 – Wichtig** | USP: Großeltern-Netz (Fern-Babysitten + Inaktivitätswächter mit Videoanruf) – nach Babyphone (#476) | Integration + Karte | ✅ Erledigt `v1.0.0-rc.19` (erste Stufe) |
| **P2 – Wichtig** | USP: Sicherer Messenger für Kinder ohne Handy – nach Babyphone (#477) | Integration + Karte | ✅ Erledigt `v1.0.0-rc.19` (erste Stufe) |
| **P2 – Wichtig** | USP: Messenger per Sprache (Assist/Alexa) – nach Babyphone (#478) | Integration + Karte | ✅ Erledigt `v1.0.0-rc.19` (erste Stufe) |
| **P2 – Wichtig** | USP: Haus-Durchsage mit gesammelten Antworten – nach Babyphone (#479) | Integration + Karte | ✅ Erledigt `v1.0.0-rc.19` (erste Stufe) |
| **P2 – Wichtig** | USP: Haus mit Gedächtnis (durchsuchbare Protokolle, Fragen per Assist, Abendzusammenfassung) – nach Babyphone (#480) | Integration + Karte | ✅ Erledigt `v1.0.0-rc.19` (erste Stufe) |
| **P3 – Idee** | Babyphone Server-Modus: eigene App (ffmpeg + ai-edge-litert + YAMNet + Klassifikator aus #472) am Kamerastream, ohne Tablet; nicht in der Integration, da keine musl-Wheels für HA OS | App/Integration | ✅ Erledigt `v1.0.0-rc.23` |
| **P3 – Idee** | Dienst für Festnetz-Anrufe per Service Call: Nummer wählen, Leitung wählbar (lokale FRITZ!Box oder direkt sipgate.de), optional Ansage per TTS, Antwort per Tastendruck als Rückgabe/Event (Idee 21.12.) | Integration/Telefon-App | 💡 Idee |
| **P3 – Idee** | Geräuschwächter: Baby, Hund, Katze, Alarm parallel erkennen (#468) | Integration/Karte | ✅ Erledigt `v1.0.0-rc.18` |
| **P2 – UI** | Kamera-/Klingel-Ansicht in Gruppen aufräumen (#469) | Karte | ✅ Erledigt `v1.0.0-rc.18` |
| **P3 – Idee** | Layout-Vorlagen für ChatAssistant (Umfang offen) | Karte | 💡 Idee |
| **P3 – Idee** | Großeltern-Netz: Hilfe-/Rauchmeldung beim Empfänger laut (Push mit kritischem Ton, Echo-Ansage) statt nur HA-Benachrichtigung (Folge #476, #500) | Integration | ✅ Erledigt `v1.0.0-rc.22` |
| **P2 – Feature** | Verbundene Häuser geben sich gegenseitig einzelne Entitäten frei, zuerst nur zum Ansehen; Konzept: docs/PLAN_entitaeten_teilen.md; Ziel 1.2.0 | Integration | 🔵 In Arbeit |
| **P2 – Idee** | Urlaubsvertretung für Freunde: Der Nachbar sieht Wassermelder, Fenster, Temperatur und Bodenfeuchte, die Freigabe endet am gewählten Tag von selbst; später auch Licht, Rollläden und Bewässerung steuern; baut auf der Entitätsfreigabe auf (Jan 25.12.) | Integration | 💡 Idee |
| **P3 – Idee** | Dateitransfer zwischen zwei HA-Instanzen bei bestehender Verbindung (siehe PLAN_entitaeten_teilen.md) | Integration + Karte | 💡 Idee |
| **P3 – Idee** | App für Android und iPhone für Nicht-HA-Benutzer (erst PWA auf Basis des Raums, dann ggf. native Hülle mit Push) | App | 💡 Idee |
| **P3 – Technik** | Haus-Durchsage: Handy-Zuordnung liest interne Daten der Mobile-App-Integration (hass.data["mobile_app"]) – bei HA-Updates prüfen, öffentliche Schnittstelle suchen | Integration | 📋 Geplant |
| **P1 – Sicherheit** | Nachprüfung aller Schnittstellen seit rc.2 + Bedrohungsmodell (docs/BEDROHUNGSMODELL.md); Fund: getipptes Assist umging Kinder-Sperre über Messenger per Sprache | Claude 22.12. | ✅ Erledigt `v1.0.0-rc.20` |
| **P3 – Sicherheit** | Kinder-Messenger: Mengenbegrenzung beim Senden (Codex #503) | Integration | ✅ Erledigt `v1.0.0-rc.23` |
| **P2** | Babyphone: Bildschirmschoner (Sternenhimmel/Mond) und lokal erzeugte Einschlafmusik am Kinderzimmer-Tablet (#505/PR #507) | Codex | ✅ Erledigt `v1.0.0-rc.23` |
| **P3** | Babyphone Server-Modus: eigene HA-App hört Kamerastreams ab, ohne Tablet (#506/PR #508, App 0.1.0) | Codex | ✅ Erledigt `v1.0.0-rc.23` |
| **P2** | Babyphone-Status: grüner statt roter Punkt bei „Kamera und Mikrofon aktiv“ (Rot nur für Fehler), „Nicht stören“ ohne Rot (Jan 22.12., nach #509) | Karte | ✅ Erledigt `v1.0.0-rc.24` |
| **P3 – Idee** | Babyphone-Einschlafmusik über Music Assistant: Playlist/Radio/Spotify per Suche auf MA-Lautsprecher im Kinderzimmer, Timer, Ausblenden, bei Weinen leiser (Konzept docs/KONZEPT_einschlafmusik_music_assistant.md, erst nach 1.0.0 – Jan 22.12.) | Karte + Integration | ✅ Erledigt `v1.1.0-beta.8` |
| **P2** | Babyphone: Elterngerät merken, nach Standby automatisch wieder verbinden, Alarm-Push öffnet Live-Ansicht (#493, Jans Gerätetest 22.12.) | Codex | ✅ Erledigt `v1.0.0-rc.21` |
| **P1** | Kein Ton bei Türklingel-„Zuhören“ und Babyphone „Ton an“ auf dem iPhone: Stummschalter freigeben (audioSession playback), Eufy-Ton automatisch verstärken (22.12.) | Claude | ✅ Erledigt `v1.0.0-rc.21` |
| **P2** | Babyphone-Popup im Stil des Türklingel-Popups (#497) | Codex | ✅ Erledigt `v1.0.0-rc.22` |
| **P2** | Babyphone-Startdialog entschlacken: Geräusche als Chips, Rest unter „Feineinstellungen“, Startknopf unten fest (#498, nach #497) | Codex | ✅ Erledigt `v1.0.0-rc.22` |
| **P2** | Türklingel-Push zeigt in Zeile 2, was der Besuch gesagt hat („Besuch: …“, max. 160 Zeichen, nur Handy-Push, nicht bei abgelehntem Mitschreiben) (22.12.) | Claude | ✅ Erledigt `v1.0.0-rc.21` |
| **P2** | Einschlafmusik über Lautsprecher: Fällt das Tablet aus, spielt der Lautsprecher trotz Timer weiter; außerdem wird die vorherige Lautstärke nach dem Ende nicht wiederhergestellt (22.12.) | Karte | ✅ Erledigt `v1.0.0-rc.24` |
| **P3** | Anrufansicht am Handy: Kopfzeile „Hauskonferenz ( 1 Stationen)“ bricht unschön um, Einzahl fehlt (22.12., bei neuen Screenshots aufgefallen) | Karte | ✅ Erledigt `v1.0.0-rc.24` |
| **P3** | Klingel-Pop-up: „Schließen“ ist rot, obwohl Rot nur für Fehler und Auflegen gedacht ist; neutral gestalten (22.12.) | Karte | ✅ Erledigt `v1.0.0-rc.24` |
| **P2** | UI-Tests: Referenzbilder in `tests/ui/baseline` sind veraltet (Startseite weicht 4,8 % ab), nach dem Design-Stand für 1.0.0 erneuern (22.12.) | Tests | ✅ Erledigt `v1.0.0-rc.24` |
| **P2** | Babyphone: eigene Einschlafmusik aus HA-Medienordner oder über HA-Lautsprecher/Spotify (Codex #509/PR #511) | Codex | ✅ Erledigt `v1.0.0-rc.24` |
| **P2** | Babyphone-App 0.2.0: Kamera-Entität statt URL, Empfänger per Name, Autostart (Codex #510/PR #512) | Codex | ✅ Erledigt `v1.0.0-rc.24` |
| **P3 – Sicherheit** | Kinder-Messenger: Sendelimit-Hinweis per Push nur an Eltern-Handys (Codex #516/PR #518) | Codex | ✅ Erledigt `v1.0.0-rc.24` |
| **P3 – Funktion** | Statistik zurücksetzen („Neu zählen ab heute“): Knopf im Reiter „Statistik“ setzt nur den Startpunkt für Anrufstatistik und Messenger-Zähler neu, die Anrufliste bleibt erhalten, rückgängig machbar, nur für die eigene Person; gilt auch für die Babyphone-Zahlen (Jan, 22.12.) | Karte, Anrufbuch | ✅ Erledigt `v1.1.0-beta.5` |
| **P2 – Funktion** | QR-Klingel (#437): Besucher scannen ein Schild und klingeln ohne App und Konto, nur Ton oder mit Bild, und hinterlassen sonst eine Nachricht. Seite, Annehmen, Einrichtung und Druck sind fertig, der Test mit echten Handys und TURN-Server steht aus (Jan 24.12.) | Integration + Karte | ✅ Erledigt `v1.1.0-beta.5` |
| **P2 – Funktion** | Telefon-Türsteher (#438): Nimmt am Festnetz niemand ab, fragt ein Assistent nach Name und Anliegen und schickt eine Zusammenfassung. Backend, Karte und Telefon-App 2026.12.10 fertig, der Test mit einem echten Anruf steht aus (Jan 24.12.) | Integration + Karte + App | ✅ Erledigt `v1.1.0-beta.6` |
| **P3** | Hinweistext zu „Alle gespeicherten Einträge jetzt löschen“ (`call_log_clear`) nennt nur das Anrufbuch, gelöscht werden auch die Messenger-Zähler (22.12.) | Texte | ✅ Erledigt `v1.0.0-rc.25` |
| **P1 – Bedienung** | Türassistent: alle Einstellungen gebündelt in den Integrationsoptionen, Status in der Karte (#524/#528) | Optionen + Karte | ✅ Erledigt `v1.0.0-rc.25` |
| **P1 – Fehler** | iPhone: Einschlafmusik (Klang/Eigene Musik) bleibt stumm, Knopf zeigt aber „Musik stoppen“ ohne Meldung. Verdacht: Ausgabe über Hörmuschel bei aktivem Mikro bzw. ruhender AudioContext ohne `resume()` im Tipp. Quellwechsel wirkt erst nach Babyphone-Neustart; Auto-Start auch mit Bildschirmschoner (Jan, 22.12.) | Karte | ✅ Erledigt `v1.0.0-rc.25` |
| **P1 – Fehler** | Optionen → Karte anzeigen: Gibt es die Seite schon, ist „aus der Seitenleiste entfernen“ vorausgewählt, ein schnelles OK entfernt sie. Nichts Löschendes vorauswählen; danach Warnsatz im Wiki (Installation) wieder entfernen (Schnellstart-Test #529, 22.12.) | `config_flow.py`, Wiki | ✅ Erledigt `v1.0.0-rc.26` |
| **P3** | Ortsauswahl: „eines deiner 0 Dashboards“ / „1 Dashboards“ – Einzahl und Null-Fall (Schnellstart-Test #529, 22.12.) | Texte | ✅ Erledigt `v1.0.0-rc.26` |
| **P2 – Fehler** | „Schnellantwort an Besucher senden“ mit „Paket ablegen“ erscheint auch bei Anrufen zwischen Stationen im Haus – nur bei Türklingel-Anrufen zeigen (Schnellstart-Test #529, 22.12.) | Karte | ✅ Erledigt `v1.0.0-rc.26` |
| **P3** | Optionsmenü: Statuszeilen folgen der Serversprache, der Rest der Kontosprache (Schnellstart-Test #529, 22.12.) | `config_flow.py` | ✅ Erledigt `v1.0.0-rc.26` |
| **P1 – Babyphone** | Einschlafmusik von den Eltern-Geräten fernsteuern: Player gespiegelt auf jedem verbundenen Gerät (Musik wechseln, Lautstärke, Start/Stopp, Status live), damit man nicht ins Kinderzimmer muss; laufender Titel sichtbar, im Bildschirmschoner harmonisch (rieselnd oder Laufband, nachttauglich); minimale/maximale Lautstärke am Kinderzimmer-Gerät (Jan 23.12., #533) | Karte + `babyphone.py` | ✅ Erledigt `v1.0.0-rc.29` |
| **P1 – Babyphone** | Eigene Einschlafmusik am Kinderzimmer-Gerät nicht als Weinen/Geräusch werten: bei Verdacht Musik kurz ausblenden und nachhören (Jan 23.12., #535) | Karte | ✅ Erledigt `v1.0.0-rc.30` |
| **P2 – Babyphone** | Mehr Einschlaflieder (gemeinfreie Melodien als eigene Arrangements in Web Audio, keine GEMA, keine Dateien; mehrere Klangfarben, Naturklänge) und fantasievolle neue Bildschirmschoner (Mockups, Jan wählt) (Jan 23.12., #536) | Karte | ✅ Erledigt `v1.0.0-rc.30` |
| **P1 – Babyphone** | Empfängergeräte merken: einmal anhaken, auch offline wählbar, später dazukommende verbinden automatisch (Jan 23.12., dringend, #537) | Karte + Backend | ✅ Erledigt `v1.0.0-rc.26` |
| **P3 – Babyphone** | Schnellstart: Babyphone mit einem Tipp mit den gespeicherten Einstellungen starten (Rest aus #537) | Karte | ✅ Erledigt `v1.0.0-rc.35` |
| **P2 – Babyphone** | Akku-Warnung: Hinweis ans Elterngerät, wenn das sendende Gerät nicht am Strom hängt oder unter 20 % fällt; auf iPhone/iPad über den ausgewählten Akkusensor der HA-App | Karte + Backend | ✅ Erledigt `v1.0.0-rc.35` |
| **P1 – Babyphone (Ausfallsicherheit)** | Codeprüfung 23.12.: (1) kein Push, wenn Sender ausfällt/endet; (2) Elterngerät zeigt Verbindungsverlust nur als Text, ohne Warnton; (3) HA-Neustart/Neuladen beendet Sitzung, Wiederaufnahme endet still; (4) ein Fehler beim Melden eines Geräuschs beendet das Babyphone; (5) Weinalarm-Push ohne Dringlichkeit (iOS kritisch wie bei Familienalarm); (6) Handy-Alarm je Sitzung neu zu wählen; (7) Wake Lock nach App-Wechsel nicht erneuert (#539) | Karte + Backend | ✅ Erledigt `v1.0.0-rc.26` |
| **P1 – Bedienung** | Ungelesene Nachrichten aller Module als Zahl am ChatAssistant-Eintrag der HA-Seitenleiste, wie bei Benachrichtigungen (Jan 23.12., auf jeden Fall nötig, #541) | Karte + Backend | ✅ Erledigt `v1.0.0-rc.28` |
| **P2 – Babyphone** | Gegensprechen vom Elterngerät ins Kinderzimmer (bisher nur Empfang) + Pegelanzeige am Elterngerät (Codeprüfung 23.12.) | Karte + Backend | ✅ Erledigt `v1.1.0-beta.7` |
| **P1 – Fehler** | Türassistent: Das Vorgabemodell der aktuellen Whisper-App (Deutsch, „auto“) versteht ein einzelnes „Ja“ als „Yeah“, „Ya“ oder „Я“, dann gilt die Zustimmung als nicht gegeben; solche Schreibweisen im deutschen Gespräch als Ja werten, ohne auf Englisch zu wechseln (Messung 24.12., Computerstimme) | Integration | ✅ Erledigt `v1.1.0-beta.9` |
| **P1 – Sicherheit** | Erlaubte Bereiche je Benutzer: Administrator legt fest, welche Reiter und Funktionen ein Benutzer nutzen darf (z. B. nur Chat und Xplora), auch im Server geprüft, nicht nur ausgeblendet (Jan 24.12.) | Integration, Karte | ✅ Erledigt `v1.1.0-rc.1` |
| **P1 – Alleinstellung** | Systemcheck mit Verbesserungsvorschlägen: vergleicht Einstellungen mit Gerät, Netz und HA-System und sagt, was zu ändern ist (Auflösung, Bilder pro Sekunde, WLAN-Empfang …), möglichst mit Knopf zum Übernehmen (Jan 24.12.) | Integration, Karte | 🔵 In Arbeit (Stufe 1 „dieses Gerät“ in `v1.1.0-rc.5`) |
| **P1 – Türklingel** | Reolink-Kameras sowie Reolink- und Ring-Türklingeln: 1. Klingeln, Livebild und Sprechen über die HA-Kamera (HA-Funktion „Two-way audio“), 2. autonomer Türassistent auf Reolink, 3. Ring prüfen. Dazu jede beliebige Kamera mit eigenem Klingelknopf und optionalem Türöffner als Türklingel anlegen (✅ in `v1.1.0-beta.9`; Sprechen, Reolink und Ring folgen) (Jan 24.12.) | Integration, Karte | 🔵 In Arbeit |
| **P3 – Technik** | Quality Scale Platin: FRITZ!Box-Telefonbuch asynchron abrufen statt über fritzconnection, letzte offene Platin-Regel (async-dependency), Chat Assistant 2 (Jan 25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.4` |
| **P1 – Alleinstellung** | Anruf mit Untertiteln für Schwerhörige: große Schrift, Lichtblitz beim Klingeln, getippte Antworten werden vorgelesen, auch am Festnetz (Idee, Jan 24.12.) | Integration, Karte | 🧪 Test `1.1.0-rc.46` |
| **P1 – Alleinstellung** | Der Anruf, der das Haus kennt: Beim Anruf zeigt die Karte passende Infos aus HA und Knöpfe wie Licht oder Garage (Idee, Jan 24.12.); Konzept und Entwurf fertig (#611), zurückgestellt (Jan 25.12.) | Integration, Karte | 💡 Idee |
| **P2 – Alleinstellung** | Vorlesen aus der Ferne: gemeinsame Buchseiten im Videoanruf, danach Licht dimmen und Einschlafmusik (Idee, Jan 24.12.) | Integration, Karte | 💡 Idee |
| **P2 – Alleinstellung** | Notfall-Ablauf bei Rauch- oder Wasseralarm: Alarm auf allen Geräten, Livebild, „Bin in Sicherheit“, wer nicht antwortet, wird angerufen (ersetzt keinen Notruf) (Idee, Jan 24.12.) | Integration, Karte | 💡 Idee |
| **P2 – Alleinstellung** | Stiller Hilferuf: vereinbartes Wort oder Knopfdruck informiert die Familie unauffällig (Idee, Jan 24.12.) | Integration, Karte | 💡 Idee |
| **P2 – Alleinstellung** | Zeitkapsel: Videogrüße aufnehmen, das Tablet spielt sie am gewählten Tag ab (Idee, Jan 24.12.) | Integration, Karte | 💡 Idee |
| **P2 – Babyphone (iPhone)** | Ideen 23.12.: Bild im Bild; kritische Weinalarm-Meldung mit Bild + 10-s-Ton; Aktionsknöpfe (Ansehen/Spieluhr/Leiser/Beruhigen); Babyphone als HA-Entitäten (Widget, Siri, Watch); Watch-Vibration + Zurücksprechen; Start per Fokus „Schlafen“; Wake Lock + Geführter Zugriff; Akku-Warnung; Schlafprotokoll; Raumklima im Bildschirmschoner | Karte + Backend | 💡 Idee |
| **P3 – Architektur (nach 1.0.0)** | Karte in Module aufteilen (Babyphone, Türklingel, Chat … als eigene Dateien, Nachladen bei Bedarf); weiterhin eine Karte, keine Einzelkarten (Jan 23.12.) | Karte | 💡 Idee |
| **P3 – Architektur (nach Modulen)** | Einzelkarten für Nutzer: Babyphone-, Türklingel-, Chat-Karte frei im Dashboard verteilbar, auf gemeinsamem Kern (Station, Anrufe, Klingelfenster nur einmal pro Gerät) (Jan 23.12., unbedingt merken) | Karte | 💡 Idee |
| **P1 – Babyphone** | Geräteliste aufräumen: alte Browser-Kennungen unter „Ältere Geräte“ einklappen; Fenster hält Abstand zur Dynamic Island (Jan 23.12.) | Karte + Backend | ✅ Erledigt `v1.0.0-rc.27` |
| **P2 – Babyphone** | Fünf neue Bildschirmschoner (Teil B von #536, Jans Auswahl) | Karte | ✅ Erledigt `v1.0.0-rc.28` |
| **P1 – Babyphone** | Bildschirmschoner im laufenden Betrieb wechseln, am Kindergerät und vom Elterngerät aus; am Kindergerät auch die Musik direkt in der Bedienleiste wechseln (Jan 23.12.) | Integration, Karte | ✅ Erledigt `v1.0.0-rc.31` |
| **P1 – Idee** | Babyphone: weitere Motive für den Bildschirmschoner (Jan 23.12.) | Karte | ✅ Erledigt `v1.0.0-rc.33` |
| **P1 – Idee** | Babyphone: eigene Bilder, Videos und Musik hochladen oder in einem Ordner ablegen (Jan 23.12.) | Karte | ✅ Erledigt `v1.0.0-rc.33` |
| **P1 – Fehler** | Klingel-Einstellungen und Xplora-Handys: Speichern scheiterte bei ausgewähltem Offline-Gerät (Jan 23.12.) | Optionen | ✅ Erledigt `v1.0.0-rc.33` |
| **P1 – Fehler** | iPhone: Mikrofon nach Babyphone oder Klingel gesperrt (Jan 23.12.) | Karte | ✅ Erledigt `v1.0.0-rc.33` |
| **P2 – Fehler** | Zwei wackelige CI-Tests: Optionen-Menü nach Kontosprache und Telefon-Weiterleitung | Tests | ✅ Erledigt `v1.0.0-rc.34` |
| **P2 – Idee** | Nach 1.0.0: SIP- und ESP32-Geräte als Station einbinden (SIP-Klingel, Tischtelefon, ESP32-Sprechstelle), damit es auch ohne offenes Dashboard klingelt. Keine eigene Telefonanlage (Jan 23.12.) | Telefonie | 💡 Idee |
| **P1 – Fehler** | Nach einem HA-Neustart nutzt die offene Karte alte signierte Adressen (Chatbilder, Medien, Klingelfotos): HA meldet ungültige Anmeldeversuche, bei aktiver IP-Sperre droht dem eigenen Gerät die Sperre. Adressen beim Wiederverbinden und nach Ablauf verwerfen; vor 1.0.0 | Karte | ✅ Erledigt `v1.0.0-rc.34` |
| **P3 – Fehler** | Rest dazu: Ein langes Lied oder einzelnes Video im Babyphone, das beim HA-Neustart läuft und noch nicht fertig geladen ist, kann einmal mit der alten Adresse nachladen. Geprüft: tritt nicht auf, Musik und Video enden schon beim Verbindungsabbruch; mit Test abgesichert | Karte | ✅ Erledigt `v1.1.0-beta.5` |
| **P1 – Idee** | Babyphone: Kamerabild als Bild im Bild auf dem Bildschirmschoner (Jan 23.12.) | Karte | 📋 Geplant |
| **P2 – Idee** | Babyphone: Steuerleiste des Bildschirmschoners schon beim Bewegen der Maus zeigen (Jan 23.12.) | Karte | ✅ Erledigt `v1.0.0-rc.33` |
| **P1 – Fehler** | Ungelesen-Zahl fehlt mit dem Plugin Custom Sidebar und ist nach dem Lesen am Handy zu niedrig (Jan 23.12., #562) | Karte, Messenger | ✅ Erledigt `v1.0.0-rc.32` |
| **P1 – Fehler** | Raum-Code: Chat geht nicht, Schlüssel wird nie gesendet (#561) | Karte | ✅ Erledigt `v1.0.0-rc.32` |
| **P1 – Doku** | Wiki DE/EN angleichen, englische Kartentexte und falsche Datenschutz-Aussagen (Raum-Code, Festnetz im Anrufbuch) korrigieren (#560) | Karte, Doku | ✅ Erledigt `v1.0.0-rc.31` |
| **P3 – Aufräumen** | Nach 1.0.0: ungenutzten Code aus Karte und Integration entfernen (Codex-Prüfung 23.12.) | Integration, Karte | 📋 Geplant |
| **P1 – Fehler** | Fehlersuche vor 1.0.0 (#545): Push-Empfänger, Festnetz-Anonymisierung, Protokoll, beschädigte Anrufliste, Aufräumen nach Startfehler | Integration | ✅ Erledigt `v1.0.0-rc.28` |
| **P2 – Bedienung** | Ungelesen-Zahl in der Seitenleiste auch für Nicht-Administratoren mit freigegebenen Telegram-Kontakten | Integration | ✅ Erledigt `v1.0.0-rc.35` |
| **P3 – Technik** | Tests, die unter Last schwanken: test_search_all (Zeitlimit 0,05 s), test_options_menu_account_language („frozen router“ in der CI) | Tests | ✅ Erledigt `v1.1.0-rc.10` |
| **P1 – Fehler** | Ein Gerät genau einmal erkennen: gleiche Kennung bei anderer Adresse oder gelöschtem Browserspeicher, Doppelte zusammenführen (#556, Jan 23.12.) | Integration, Karte | ✅ Erledigt `v1.0.0-rc.29` |
| **P1 – Fehler** | Fehlersuche vor 1.0.0, Runde 2 (#551): geplante Nachrichten, Matrix-Abruf, private Daten im Protokoll | Integration | ✅ Erledigt `v1.0.0-rc.29` |
| **P2 – Statistik** | Babyphone und Geräuschwächter in der Statistik: Laufzeit, Alarme je Geräusch, Ausfälle (#554, Jan 23.12.) | Integration, Karte | ✅ Erledigt `v1.0.0-rc.35` |
| **P2 – Fehler** | Türklingel Eufy: Ist der Stream vor dem Stoppen schon selbst abgelaufen, startet das Livebild jetzt trotzdem neu | Integration | ✅ Erledigt `v1.0.0-rc.36` |
| **P2 – Design** | Ansicht am laufenden Babyphone im Stil von Türklingel und Chats: Status, Vorschau, Mikrofonpegel, Geräteliste, runder Stoppknopf (Jan 24.12.) | Karte | ✅ Erledigt `v1.0.0-rc.36` |
| **P2 – Design** | Babyphone-Ansicht: Erkennungsmodell mit grünem Punkt und Klartext statt nur „YAMNet“, Mikrofonwerte ohne Fragezeichen (Safari meldet nicht alle), Vorschau im Hochformat ohne schwarze Ränder (Jan 24.12.) | Karte | ✅ Erledigt `v1.0.0-rc.37` |
| **P2 – Funktion** | Babyphone: Musik zusammen mit dem Bildschirmschoner starten, als Auswahl „Aus / mit dem Babyphone / mit dem Bildschirmschoner“ (Jan 24.12.) | Karte | ✅ Erledigt `v1.0.0-rc.37` |
| **P2 – Idee** | Babyphone: weitere Motive für den Bildschirmschoner, Vorschlag: Nachtzug, Nordlicht mit Eisbären, Schlafende Dinos, Baumhaus im Regen, Meeresschildkröte, Laternenfest (Jan 24.12.) | Karte | ✅ Erledigt `v1.1.0-beta.5` |
| **P1 – Fehler** | Babyphone: Elterngerät hält den Bildschirm nicht an, im Ruhezustand können Ton und Bild abbrechen; Live-Ansicht hält wach und meldet sich als Medienwiedergabe an (Jan 24.12.) | Karte | ✅ Erledigt `v1.1.0-beta.9` |
| **P2 – Idee** | Babyphone: Nachtlicht und Raumklima am Elterngerät: Lampe mit Timer schalten, Temperatur und Luftfeuchte sehen, auch im Bildschirmschoner, Meldung bei zu warm, zu kalt oder zu trocken (Jan 23./24.12.) | Karte + Integration | ✅ Erledigt `v1.1.0-rc.6` |
| **P2 – Idee** | Babyphone: Livebild am Elterngerät vergrößern, verschieben und als Foto speichern (Jan 24.12.) | Karte | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Idee** | Babyphone: Philips Avent als Quelle der Babyphone-App über die Integration ha-local-babyphone, erst testen (Jan 24.12.) | App | 💡 Idee |
| **P2 – Idee** | Kindertelefon: große Fotos freigegebener Personen, ein Tipp ruft an; ist niemand da, antwortet eine aufgenommene Begrüßung (Jan 24.12.) | Karte + Integration | 💡 Idee |
| **P2 – Idee** | Babyphone: zweite Runde Schlaflieder, Klänge und Motive für den Bildschirmschoner (Jan 24.12.) | Karte | ✅ Erledigt `v1.1.0-rc.1` |
| **P1 – Design** | Direktchat folgt dem hellen und dunklen Design statt immer schwarz zu sein (Jan 25.12.) | Karte | ✅ Erledigt `v1.1.0-rc.2` |
| **P2 – Fehler** | Xplora Schulzeiten/Erinnerungen: Tages-Schnellwahl (Täglich, Werktags, Wochenende) erscheint auch in jedem Listeneintrag und tut dort nichts | Karte | ✅ Erledigt `v1.1.0-rc.3` |
| **P3 – Fix** | Telefon: Nach dem Erneuern der Zugangsdaten lädt die Integration zweimal neu, einmal reicht (unschädlich, macht aber `test_ami_reauth_checks_secret_against_server` wackelig; 24.12.) | Integration | ✅ Erledigt `v1.1.0-beta.5` |
| **P3 – Fix** | Für das nächste stabile 1.0.x vormerken: nach erneuter Anmeldung nur einmal neu laden (#594 nach main übernehmen; 24.12.) | Integration | ✅ Erledigt `v1.0.1` |
| **P2 – Funktion** | Volltextsuche im Reiter „Protokolle“: findet auch Gesagtes, zeigt die Fundstelle und öffnet das Protokoll dort; jeder nur eigene Protokolle (Jan 24.12.) | Integration + Karte | ✅ Erledigt `v1.1.0-beta.4` |
| **P2 – Fix** | QR-Klingel: Verpasst ein Gerät das Ende eines Klingelns, hört es nach der Klingelzeit von selbst auf und nach dem Wiederverbinden sofort (25.12.) | Karte/Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Fix** | Türklingel mit `event`-Entität: Klingelt nicht mehr, wenn die Entität von „nicht verfügbar“ zurückkommt oder sich nur ein Attribut ändert (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Fix** | Türklingel einrichten: Bei einer Taste mit mehreren Ereignisarten ist wählbar, bei welcher es klingelt (25.12.) | Karte/Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P1 – Start** | Aufnahme in den Marketplace: Kategorien im Manifest, Hassfest verpflichtend, Lizenz auf main, HACS-Prüfung ohne Ausnahme, stabiles Release, Antrag bei hacs/default (Jan 24.12.) | Repo | 🔵 In Arbeit |
| **P1 – Datenschutz** | Abgelaufene Türnachrichten und Anruf-Medien löschen sich nach 24 Stunden von selbst, nicht erst beim nächsten Speichern | Integration | ✅ Erledigt `v1.0.0` |
| **P2 – Sprache** | Vorgegebene Push-Antworten, Ansagen, Telegram-Knöpfe und weitere Backend-Texte auf Englisch, wenn Home Assistant nicht auf Deutsch steht (Jan 24.12.) | Integration | ✅ Erledigt `v1.1.0-beta.4` |
| **P2 – Funktion** | Lange Gespräche ganz auswerten: Abschnitte einzeln auswerten und zusammenführen, statt die Mitte wegzulassen; fehlt etwas, steht es über dem Ergebnis (Jan 24.12.) | Integration + Karte | ✅ Erledigt `v1.1.0-beta.4` |
| **P3 – Idee** | Eigene Stichworte im Gespräch: tippen, die KI-Zusammenfassung greift sie auf; sichtbar nur für den Verfasser (Yogurt-Recherche 24.12.) | Integration + Karte | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Repo** | Tests, die nie in der CI laufen: `tests/test_release_verification.py`, `addon/babyphone/test_server.py`, `tools/test_eufy_talkback_probe.py`, `tools/test_eufy_dialog_lab.py` (braucht ffmpeg) und alle Browser-Tests `tests/ui/*.test.mjs`. In die CI aufnehmen, sobald das Workflow-Recht da ist (25.12.) | CI | ⏳ Offen |
| **P2 – Repo** | Die HA-Tests laufen in der CI auf Python 3.13 und damit auf Home Assistant 2026.2.3. ChatAssistant verlangt laut `hacs.json` aber mindestens 2026.11.0. Auf Python 3.14 und eine unterstützte Version umstellen, sobald das Workflow-Recht da ist (25.12.) | CI | ⏳ Offen |
| **P3 – Repo** | `npm test` startet auch die fünf Browser-Tests des Babyphones (25.12.) | Tests | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Fix** | WhatsApp: Ein Anruf mit interner Kennung (`@lid`) zeigt eine Ziffernfolge statt Name oder „Unbekannt“ (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.10` |
| **P3 – Idee** | Wörterliste für Namen und Begriffe, damit die KI-Auswertung falsch verstandene Namen richtig schreibt; die Mitschrift selbst bleibt unverändert (Yogurt-Recherche 24.12.) | Integration | ✅ Erledigt `v1.1.0-rc.5` |
| **P3 – Fix** | Einstellungen → Freunde & Remote am Handy: Überschrift „Deine Adressen“ braucht Abstand zum Kasten darunter (25.12.) | Karte | ✅ Erledigt `v1.1.0-rc.6` |
| **P1 – Fix** | Babyphone: Bildschirmschoner schließt sich beim Start der Einschlafmusik sofort wieder (Jan 25.12.) | Karte | ✅ Erledigt `v1.1.0-rc.7` |
| **P1 – Idee** | Schutzengel fürs Telefon der Eltern: Unbekannte Anrufer landen vor dem Klingeln beim Assistenten, die Familie liest im anderen Haus live mit und tippt Durchstellen, Übernehmen oder Auflegen. Schutz vor Schockanrufen und Enkeltrick. Baut auf dem Telefon-Türsteher (#438) auf, zuerst Konzept mit Rechtslage (Jan 25.12.) | Integration + Karte + Telefon-App | 💡 Idee |
| **P1 – Fix** | Babyphone-Bildschirmschoner: Raumklima überdeckt den Liedtitel. Titel steht jetzt immer darunter, in allen Motiven, hoch und quer (Jan 25.12.) | Karte | ✅ Erledigt `v1.1.0-rc.8` |
| **P2 – Fix** | Erlaubte Bereiche: Eingeschränkte Benutzer steuern mit den Diensten `call`, `set_presence`, `set_dnd` und `set_quiet` nur noch eigene Stationen (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Fix** | Türklingel mit Klingelknopf in der Karte: Der Türöffner prüft jetzt auch auf dem Server, ob gerade geklingelt wurde und von welchem Gerät (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Funktion** | Babyphone-Nachtlicht: Helligkeit und Restzeit mit Balken im Bildschirmschoner und am Elterngerät, Lampe und Timer auch im Kinderzimmer schalten, mit Timer sanft ausblenden (Jan 25.12.) | Karte + Integration | ✅ Erledigt `v1.1.0-rc.8` |
| **P2 – Fix** | Babyphone-Nachtlicht: Ist die Lampe beim Ende des Timers nicht erreichbar, geht sie aus, sobald sie wieder da ist, auch Stunden später und nach einem Neustart (Jan 25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Funktion** | Sensor „Nachtlicht aus um“ mit dem Ende des Nachtlicht-Timers, ab Werk deaktiviert (Jan 25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P1 – Idee** | Eigene Messenger-Konten je Benutzer: Jeder verbindet sein eigenes WhatsApp, Signal, Telegram, Matrix oder Discord und sieht nur seine Chats. Festnetz und Xplora bleiben gemeinsam. Konzept fertig: docs/KONZEPT_messenger_konten.md (Jan 25.12.) | Integration + Karte + Apps | 💡 Idee |
| **P3 – Fix** | Signal: Ist keine Nummer eingetragen, nimmt die Integration das erste Konto der Signal-App. Bei mehreren Konten die Nummer fest zuordnen, Voraussetzung für eigene Konten je Benutzer (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Fix** | Neuladen der Integration, während ein Messenger-Anruf klingelt: Karten und Automationen erfahren jetzt, dass er vorbei ist (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Fix** | Telefon-Türsteher: Wird die Integration während einer Nachricht neu geladen, kommt die Push-Meldung trotzdem, mit dem schon erkannten Text (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Fix** | QR-Klingel: Ist die Station im Gespräch länger als 30 Sekunden weg oder ihre Seite neu geladen, endet der Besuch und die Tür ist wieder frei (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Fix** | Wandtablet: Kehrt auch nach dem Neuladen der Integration zur vorherigen Seite zurück (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P3 – Fix** | Festnetz: Beim Neuladen während des Klingelns verschwindet die Anruf-Meldung vom Handy, dafür kommt die zum verpassten Anruf (25.12.) | Integration | ✅ Erledigt `v1.1.0-rc.9` |
| **P2 – Fix** | Status: Große Fotos werden vor dem Veröffentlichen verkleinert, statt mit „HTTP 413“ zu scheitern (25.12.) | Karte | ✅ Erledigt `v1.1.0-rc.10` |
| **P2 – Fix** | Einmal ansehen: eigener Eintrag im Büroklammer-Menü, beschrifteter Knopf, auch für HEIC-Fotos; zu große Fotos werden nach einer Ablehnung durch den Server verkleinert (25.12.) | Karte | ✅ Erledigt `v1.1.0-rc.11` |
| **P4 – Idee** | PlayStation-Chat als Messenger-Modul (Text und Bilder); inoffizielle Schnittstelle, Abruf in Abständen, Anmeldung etwa alle 2 Monate (25.12., #766), Test mit echtem Konto offen | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.29` |
| **P1 – Fix** | Babyphone übersteht einen HA-Neustart: Die Fristen laufen erst, wenn HA fertig gestartet ist, eine nicht zugestellte Ausfallwarnung wird wiederholt, und ein Kindergerät, das sich erst später zurückmeldet, überwacht weiter (Jan 25.12.) | Integration + Karte | ✅ Erledigt `v1.1.0-rc.12` |
| **P2 – Fix** | Babyphone: Warnungen zu Akku und Raumklima gelten schon vor dem Versand als gesendet. Scheitert der Versand, werden sie nicht wiederholt (26.12.) | Integration | ✅ Erledigt `v1.1.0-rc.14` |
| **P1 – Fix** | Babyphone am Elterngerät: Das Feld „Alarm per Mobile-App für diesen Sender“ war leer, kein Handy wählbar; die Handyliste landete in der Motiv-Auswahl (Jan 26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.13` |
| **P2 – Fix** | Babyphone am Elterngerät: Der Lautstärkeregler der Einschlafmusik wirkte nicht, seine Werte landeten im Pegelbalken des Kinderzimmers (26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.13` |
| **P2 – Fix** | Babyphone (Sender): gewählte Kamera und gewähltes Mikrofon aus den Einstellungen verwenden und einen Wechsel in der Vorschau merken. Bisher startet es immer mit den Standardgeräten des Browsers (Jan 26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.14` |
| **P2 – Fix** | QR-Klingel: beim Annehmen die gewählte Kamera und das gewählte Mikrofon verwenden. Chrome nahm immer die Standardgeräte (26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.14` |
| **P1 – Fix** | Der lokale Anrufverlauf gehört zum angemeldeten Konto, wenn mehrere Konten denselben Browser nutzen (26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.14` |
| **P1 – Fix** | Babyphone: Eine Ausfallwarnung geht nicht mehr verloren, wenn die Integration gerade neu lädt oder der Speicher kurz nicht lesbar ist (26.12.) | Integration | ✅ Erledigt `v1.1.0-rc.14` |
| **P1 – Fix** | Babyphone zeigt „Aktiv“ nur noch, solange Ton ausgewertet wird; stummes Mikrofon, ausgefallenes oder zu langsames Modell melden „Pausiert“ (26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.14` |
| **P3 – Fix** | Babyphone: Ist die gewählte Kamera nicht mehr da, führt ein Knopf zurück zur Kamera aus den Einstellungen (26.12.) | Karte | ✅ Erledigt `v1.1.0-rc.14` |
| **P2 – Fix** | Nachtlicht: Neuladen während eines Lampenbefehls und beschädigte Lampendaten stören das Babyphone nicht mehr (26.12.) | Integration | ✅ Erledigt `v1.1.0-rc.14` |
| **P2 – Sicherheit** | Telefonbuch, verbundene Häuser und Telefon-App: Zugangsdaten nur an die eingetragene Adresse, neue externe Adressen nur mit HTTPS, Zeitgrenze für die Anmeldung (26.12.) | Integration | ✅ Erledigt `v1.1.0-rc.14` |
| **P2 – Fix** | Neu laden der Integration: Klingel- und Wiederverbindungsfristen, Nicht stören, Ruhezeit und markierte Nachrichten bleiben erhalten (26.12.) | Integration | ✅ Erledigt `v1.1.0-rc.14` |
| **P2 – Bedienung** | **Stationen aus der Ferne neu laden** | Idee Jan 26.12.: Nach einem Update der Karte alle oder einzelne Stationen per Knopf oder Aktion neu laden, statt an jedes Gerät zu gehen. Nie während Anruf, Babyphone oder Klingeln, dann erst danach; dazu die geladene Kartenversion je Station anzeigen | – | 💡 Idee |
| **P2 – Chat** | **Automatische Antwort bei Abwesenheit** | Idee Jan 26.12.: Wer während der Abwesenheit schreibt, bekommt eine eigene Nachricht zurück. Messenger und Chat auswählbar, Text und Zeitraum einstellbar, je Kontakt einmal pro Abwesenheit, Gruppen ab Werk aus, keine Antwort auf automatische Antworten, auf Wunsch nur für bestimmte Kontakte | – | 💡 Idee |
| **P3 – Fehler** | Karte vergleicht Vorabversionen als Text: `rc.9` gilt als neuer als `rc.14`, der Hinweis auf eine veraltete Seite ist dann falsch herum und ohne Knopf (26.12., nur Beta) | – | Karte | ✅ Erledigt `v1.1.0-rc.15` |
| **P2 – Fehler** | Messenger-Chat: Eine Lesebestätigung entfernt Stern und „bearbeitet“ (26.12.) | – | Karte | ✅ Erledigt `v1.1.0-rc.15` |
| **P3 – Fehler** | Direkter Chat zeigt keine Zeilenumbrüche (26.12.) | – | Karte | ✅ Erledigt `v1.1.0-rc.15` |
| **P1 – Fehler** | Babyphone auf dem iPhone: direkt nach dem Start kein Ton, Meldung „Geräuscherkennung ausgefallen“ trotz laufendem Modell; repariert sich jetzt selbst (Jan 26.12.) | – | Karte | ✅ Erledigt `v1.1.0-rc.15` |
| **P3 – Fehler** | Raum-Chat: nicht gesendete Fotos und Sprachnachrichten als fehlgeschlagen markieren (26.12.) | – | Karte | ✅ Erledigt `v1.1.0-rc.15` |
| **P3 – Fehler** | Telefonbuch: Nummern mit „+49 (0)30“ erkennen (26.12.) | – | Integration | ✅ Erledigt `v1.1.0-rc.15` |
| **P3 – Chat** | Nachrichteninfo: anzeigen, wann eine Nachricht zugestellt wurde, nicht nur gesendet und gelesen (26.12.) | – | Karte + Integration | 💡 Idee |
| **P2 – Chat** | Feinschliff der Messenger-Chats: Anhang-Menü mit runden Symbolen, Eingabeleiste mit Kamera-Knopf, „Mehr lesen“, alle Emojis als Reaktion, Weiterleiten-Knopf, Nachrichteninfo, Blasen mit Spitze (Jan 26.12.) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.16` |
| **P2 – Babyphone** | Laufendes Babyphone als Kachel auf der Startseite, ein Tipp öffnet Bild und Ton (Jan 27.12., #704) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.17` |
| **P2 – Babyphone** | Gemerkte Geräte zeigen beim Schlafen ihren Namen statt der internen Kennung (Jan 27.12.) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.17` |
| **P2 – Babyphone** | Mehrere Babyphones und Geräuschwächter gleichzeitig überwachen: gemeinsame Ansicht für bis zu vier Räume, Raumname in Push und Ansage (Jan 27.12., geplant für 1.2.0) | – | Karte + Integration | 🧪 Test `1.1.0-rc.44` |
| **P1 – Datenschutz** | Mitschreiben in der Konferenz ab drei Personen startet je Gerät erst nach der eigenen Zustimmung (27.12., #707, auch 1.0.x) | – | Karte | ✅ Erledigt `v1.1.0-rc.18` |
| **P2 – Anrufe** | Klingelnde Karte nach kurzem Verbindungsabbruch: Hat der Anrufer inzwischen aufgelegt, klingelt sie weiter (27.12., #709, auch 1.0.x) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.18` |
| **P2 – Babyphone** | Raumklima: in der Auswahl den aktuellen Wert zeigen und Sensoren ohne Wert kennzeichnen, damit man keinen toten Sensor wählt (27.12.) | – | Karte | 💡 Idee |
| **P1 – Babyphone** | Im System stumm geschaltetes Mikrofon gilt nicht mehr als „Aktiv“, eindeutige Fälle melden sich bei den Eltern (Jan 27.12., #710, auch 1.0.x) | – | Karte | ✅ Erledigt `v1.1.0-rc.19` |
| **P1 – Ton** | Nach einem Popup geht das Mikrofon in AI Sessions nicht mehr: Karte gibt ihre stille Tonausgabe frei (Jan 27.12., #711, auch 1.0.x) | – | Karte | ✅ Erledigt `v1.1.0-rc.19` |
| **P3 – Babyphone** | Lautstärke der Elternstimme im Kinderzimmer einstellbar (Jan 27.12.) | – | Karte | ✅ Erledigt `v1.1.0-rc.19` |
| **P2 – Tür** | Türassistent bricht ab, wenn die Klingel langsam streamt; Ausfall wird jetzt angezeigt (Jan 27.12., #715, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.19` |
| **P2 – Babyphone** | Fünf 3D-Bildschirmschoner: Trauminseln, Traumgläser, Steinzeitnacht, Nachtriff, Schneekugel (Jan 26.12., vorgezogen 27.12., #660, #693) | – | Karte | ✅ Erledigt `v1.1.0-rc.19` |
| **P3 – Sicherheit** | Schalter „Einstellungen ausblenden“ je Benutzer, zum Beispiel für Kinderkonten (Jan 27.12., Ziel 1.2.0) | – | Integration, Karte | 💡 Idee |
| **P3 – Sicherheit** | Erlaubte Bereiche: beim ersten Einschränken ist nichts angehakt, und die Freigabe der Xplora-Uhr lässt sich gleich im selben Schritt setzen (27.12.) | – | Integration | 💡 Idee |
| **P2 – Fix** | Benutzer ohne Bereich „Festnetz“ sehen im Anrufbuch trotzdem Festnetzanrufe (Jan 27.12.) | – | Integration | ✅ Erledigt `v1.1.0-rc.20` |
| **P3 – Fix** | Karte fragt für Benutzer ohne freigegebene Kontakte den Kinder-Messenger ab und erzeugt „Unauthorized“ im Log (27.12.) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.20` |
| **P2 – Babyphone** | Neu angemeldetes Gerät desselben Benutzers sieht ein laufendes Babyphone nicht und bekommt keinen Hinweis, warum (Jan 27.12.) | – | Integration, Karte | ❌ Verworfen (Jan 28.12.: nur ausgewählte Geräte) |
| **P2 – Babyphone** | Stopp bei fehlender Verbindung geht verloren und zählt als Ausfall (Jan 27.12., #720, auch 1.0.x) | – | Karte | ✅ Erledigt `v1.1.0-rc.20` |
| **P2 – Babyphone** | Nach dem Stopp bleibt die Ausfallwarnung ohne Entwarnung stehen (Jan 27.12., #718, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.20` |
| **P3 – Fix** | Discord-Reiter ohne Symbol (Jan 27.12., #719, auch 1.0.x) | – | Karte | ✅ Erledigt `v1.1.0-rc.20` |
| **P2 – Babyphone** | Nach dem Speichern der Optionen startet der Sender die Aufnahme neu. Hängt oder scheitert die Kamera dabei, braucht es ein Zeitlimit und neue Versuche statt eines Abbruchs (27.12.) | – | Integration, Karte | ⏳ Offen |
| **P1 – Fix** | WhatsApp koppeln: QR-Code bleibt leer (Jan 27.12., #725, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.21` |
| **P1 – Fix** | Vorgeschlagene Adresse der WAHA- und Signal-App stimmt bei Installation über das Repository nicht (Jan 27.12., #724, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.21` |
| **P2 – Fix** | WhatsApp: Knopf für einen neuen QR-Code, wenn der alte abgelaufen ist (Jan 27.12., #726, auch 1.0.x) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.22` |
| **P2 – Design** | Einheitliche Icons für alle ChatAssistant-Apps (Jan 27.12., #727) | – | Apps | ✅ Erledigt `v1.1.0-rc.22` |
| **P4 – Idee** | PlayStation-Party: Sprachchat aus ChatAssistant, als eigene App auf Basis von [chiaki-ng-core](https://github.com/chiaki-ng/chiaki-ng-core) (AGPL). Kann laut Quelltext Partys beitreten, Stimmen empfangen und das Mikrofon senden, ohne laufende Konsole; nicht selbst getestet. Zuerst kleiner Versuch mit Zweitkonto. Risiko: inoffizieller Zugang, Sperre möglich. Frühestens nach 1.3.0 (Jan 27.12.) | – | App, Integration | 💡 Idee |
| **P2 – Chat** | Archivierte Chats: archivieren und zurückholen, eigene Zeile über der Liste, je Benutzer (Jan 28.12., #732) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.22` |
| **P2 – Chat** | WhatsApp-Profilbilder in Chatliste und Chat (Jan 27.12., #730) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.22` |
| **P1 – Fix** | Matrix, Discord und Telegram: elf Fehler bei Einrichtung und Anmeldung (#731, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.22` |
| **P1 – Fix** | Signal: Antwort beim Senden richtig auswerten (#729, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.22` |
| **P1 – Fix** | Signal: Verlauf gehört zum angemeldeten Konto, beim Kontowechsel wird nichts vermischt (#737, auch 1.0.x) | – | Integration | 🔎 Im PR |
| **P2 – Fix** | Signal-App: Nachrichten warten beim Server, solange Home Assistant nicht zuhört (#734, auch 1.0.x) | – | App | 🔎 Im PR |
| **P2 – Fix** | Geplante Nachrichten: unklares Ergebnis wird nicht erneut gesendet, Karte zeigt es an (#735, #736, auch 1.0.x) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.23` |
| **P2 – Fix** | Signal: Koppeln, mehrere Konten, PIN- und SMS-Fehler (#738, #739, #740, #750, auch 1.0.x) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.23` |
| **P1 – Fix** | Babyphone: Zeitlimit, neue Versuche und andere Kamera, wenn die Kamera hängt (#741, #748) | – | Karte | ✅ Erledigt `v1.1.0-rc.23` |
| **P2 – Fix** | WhatsApp: Einrichtung nennt Passkey, falsche Adresse und QR-Ladefehler (#742, #749, auch 1.0.x) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.23` |
| **P2 – Fix** | Discord: große Anhänge kommen vollständig an (#733, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.23` |
| **P3 – Fix** | Messenger: Sendefehler übersetzt (#743), erste Chatliste wird erneut geladen (#744) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.23` |
| **P1 – Fix** | Messenger: offener Chat schließt sich bei einem Kontowechsel (#745, auch 1.0.x) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.23` |
| **P2 – Babyphone** | Push „Hört nicht mehr mit“, wenn die Live-Ansicht ungewollt endet und kein anderes Gerät zuhört (#751) | – | Karte, Integration | ✅ Erledigt `v1.1.0-rc.23` |
| **P1 – Fix** | Messenger: Nachrichtenarchiv trennt nach einem Kontowechsel nicht zwischen den Konten (Fund aus #737) | – | Integration | ⏳ Offen |
| **P3 – Bedienung** | Messenger: Fehlermeldung verdeckt am PC bis zu 4 Sekunden die Büroklammer (Fund aus #744) | – | Karte | ⏳ Offen |
| **P1 – Fix** | Babyphone: Kehrt ein Handy unter neuer Kennung zurück, führt der Tipp auf den Push trotzdem in die Live-Ansicht, danach erscheint auch die Kachel (28.12.) | – | Integration | ✅ Erledigt `v1.1.0-rc.24` |
| **P1 – Babyphone** | Laufendes Babyphone auf allen Geräten der Empfänger-Konten zeigen, Alarme nur auf den angehakten; umschaltbar in den Feineinstellungen (28.12.) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.25` |
| **P2 – Babyphone** | Alarme nachträglich bewerten: Liste auf der Startseite (Wunsch 28.12., #754) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.26` |
| **P2 – Babyphone** | Hundegebell lernt aus den Bewertungen (Wunsch 28.12., #755) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.26` |
| **P2 – Babyphone** | Rauschfilter beim Zuhören, in der Live-Ansicht schaltbar (Wunsch 28.12., #753) | – | Karte | ✅ Erledigt `v1.1.0-rc.26` |
| **P1 – Fix** | WhatsApp: eine Unterhaltung erscheint als mehrere Chats, einer heißt „None“ (#756, auch 1.0.x) | – | Integration | ✅ Erledigt `v1.1.0-rc.26` |
| **P2 – Babyphone** | Traumglas-Post: gesprochener Gruß im goldenen Glas (#688), Test am Gerät offen | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.27` |
| **P2 – Türklingel** | An der Tür live übersetzen, z. B. für Paketboten (Wunsch 28.12., #759), Test an der Klingel offen | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.27` |
| **P2 – Chat** | Einmal-Text für alle Messenger (Wunsch 28.12., #757) | – | Karte + Integration | 🔎 Im PR |
| **P2 – Chat** | Knopf „Videoanruf einladen“: Einladungslink an den Chatpartner (28.12., für 1.2.0) | – | Karte + Integration | ⏳ Offen |
| **P3 – Fix** | WhatsApp, seltener Fall: direkt nach einem Neustart gelöschte Nachricht bleibt im Archiv lesbar (Fund aus #756) | – | Integration | ⏳ Offen |
| **P3 – Freunde** | Nachbarschaftsnetz: Rauchalarm oder Paket gezielt an Nachbarn melden | – | Integration | 💡 Idee |
| **P3 – Telefon** | Telefon-Türsteher: laufendes Gespräch in der Karte übernehmen | – | Karte + Integration | 💡 Idee |
| **P2 – Chat** | Messenger-Nachrichten direkt aus der Push beantworten (Wunsch 29.12., #760), Test am iPhone offen | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.28` |
| **P2 – Chat** | Gemeinsamer Posteingang als Option (Wunsch 29.12., #761) | – | Karte | ✅ Erledigt `v1.1.0-rc.28` |
| **P4 – Idee** | Nachrichten eines Messengers im Lieblings-Messenger empfangen und dort beantworten (29.12.); WhatsApp meldet eigene Nachrichten nicht, bräuchte zweite Nummer | – | Integration | 💡 Idee |
| **P1 – Architektur** | Nur öffentliche Schnittstellen von Xplora und Telegram-Bot, kein automatisches Neuladen (29.12., #762, #765) | – | Karte + Integration | ✅ Erledigt `v1.1.0-rc.28` |
| **P1 – Fehler** | PlayStation-Chat: Chatliste lud nicht, weil die Sprachangabe fehlte; Fehlergrund in Karte und Protokoll (29.12., #767). Verlauf, Senden und Bilder mit echtem Konto noch offen | – | Integration + Karte | ✅ Erledigt `v1.1.0-rc.30` |
| **P1 – Fehler** | PlayStation-Chat: Einzelchats fehlten in der Liste, weil ihre Kennung `~` und einen Punkt enthält (29.12., #768). Liste und Verlauf mit echtem Konto geprüft, Senden und Bilder noch offen | – | Integration | ✅ Erledigt `v1.1.0-rc.31` |
| **P2 – Fix** | Babyphone: Warnungen zum Akku gelten schon vor dem Versand als gesendet. Scheitert der Versand, werden sie nicht wiederholt (26.12.) | Integration | ⏳ Offen |
| **P2 – Anrufe** | Abgebrochene Anrufe geben die Kamera frei, verspätete Ablehnungen und altes Klingeln stören nicht mehr (27.12., #709) | Karte + Integration | ✅ Erledigt `v1.0.5` |
| **P3 – Babyphone** | Gemerkte Geräte zeigen beim Schlafen ihren Namen (27.12., #706) | Karte + Integration | ✅ Erledigt `v1.0.5` |
| **P2 – Messenger** | WhatsApp: ein Chat pro Person, QR-Code neu anfordern (29.12., #725, #726, #742, #756) | Karte + Integration | ✅ Erledigt `v1.0.6` |
| **P2 – Messenger** | Signal: eigener Verlauf je Konto, klare PIN- und SMS-Fehler (29.12., #729, #737–#739) | Integration | ✅ Erledigt `v1.0.6` |
| **P2 – Babyphone** | Kamera hängt beim Start, Stoppen nach Verbindungsabbruch (29.12., #721, #722, #741) | Karte + Integration | ✅ Erledigt `v1.0.6` |
| **P1 – Chat** | Bilder im Chat als begrenzte Vorschau statt in Originalgröße (30.12., #789) | Karte | ✅ Erledigt `v1.0.8` |
| **P1 – Marketplace** | Eigener FRITZ!Box-Zugang, keine Telefonnummern in Sensor-Attributen (30.12., #782) | Integration | ✅ Erledigt `v1.0.7` |
| **P2 – Babyphone** | Kurze Verbindungslücken abwarten (30.12., #777) | Karte | ✅ Erledigt `v1.0.7` |
| **P2 – Freunde** | Einladungsdialog am Handy scrollt, Code und PIN kopierbar (30.12., #779) | Karte | ✅ Erledigt `v1.0.7` |
| **P2 – Messenger** | Facebook Messenger als Versuch über eine eigene Brücken-App, Test mit echtem Konto offen (30.12., #770) | – | Integration, Karte, App | ✅ Erledigt `v1.1.0-rc.41` |
| **P2 – Automation** | Aktion „Messenger-Nachricht senden“ mit Text und Kamerabild (30.12., #772) | – | Integration | ✅ Erledigt `v1.1.0-rc.41` |
| **P2 – Messenger** | Einmal-Text für Passwörter in allen Messengern (31.12., #757) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.41` |
| **P2 – Türklingel** | Klingelbild privat speichern und mit einer Nachricht an ausgewählte Chats senden (30.12., #775) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.41` |
| **P2 – Freunde** | Entitäten freigeben, auf Wunsch schaltbar, Kacheln im Chat, persönlichen Freund für alle freigeben (30.12., #781, #784, #787, #790) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.41` |
| **P2 – Freunde** | Heimnetz-Adressen einzeln erlauben, beide Richtungen prüfen (30.12., #778) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.41` |
| **P3 – Babyphone** | Kindergerät zeigt „Pausiert“, solange ein Elternteil spricht (30.12., #793) | – | Karte | ✅ Erledigt `v1.1.0-rc.41` |
| **P2 – Kamera** | Durch Reolink-Kameras sprechen, live oder als getippter Satz; Test an der Kamera offen (31.12., #799) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.42` |
| **P2 – Babyphone** | Weinalarm mit Tasten und Kamerabild, Dringlichkeit je Konto (31.12., #696) | – | Integration, Karte | ✅ Erledigt `v1.1.0-rc.43` |
| **P2 – Babyphone** | Meldungen nennen den Raum, erster Teil der Überwachung mehrerer Räume (31.12., #705) | – | Integration | ✅ Erledigt `v1.1.0-rc.43` |
| **P2 – Kamera** | Getippte Sätze langsamer, größerer Tonvorrat; Hörtest an der Kamera offen (31.12., #801) | – | Integration | ✅ Erledigt `v1.1.0-rc.43` |
| **P3 – Babyphone** | Einstellungen unter der Live-Ansicht als einheitliche Liste (31.12., #802) | – | Karte | ✅ Erledigt `v1.1.0-rc.43` |
| **P2 – Türklingel** | Klingelknopf und Türsummer im Kamera-Reiter (31.12., #803) | – | Integration, Karte | 🧪 Test `1.1.0-rc.46` |
| **P3 – Babyphone** | Idee: Weinalarm auch auf HomePod, Google Nest und anderen Lautsprechern ansagen; Echo-Geräuscherkennung als Zusatzmelder (31.12.) | – | Integration | 📋 Geplant |
| **P1 – Türklingel** | Autonomer Türassistent für jede Kamera mit Sprechfunktion, als eigenes Modul (31.12., Plan #809) | – | Integration, Karte | 🧪 Test `1.1.0-rc.48` |
| **P2 – Türklingel** | Kameraton und Echo an Reolink-Kameras messen (31.12., #807, #808) | – | Integration | 🧪 Test `1.1.0-rc.44` |
| **P2 – Türklingel** | Flüssiger sprechen über Reolink-Kameras, Tür-Ton als eigenes Paket (31.12., #817, #818, #819) | – | Integration | 🧪 Test `1.1.0-rc.47` |
| **P3 – Türklingel** | Kameralautsprecher knackt leicht vor dem Sprechen (31.12., akzeptabel) | – | Integration | 💡 Idee |
| **P3 – Türklingel** | Sprechen über den go2rtc-Rückkanal: geprüft, nicht gebaut, weil Home Assistant keine offizielle Schnittstelle bietet (31.12., #809) | – | Integration | ⏸️ Zurückgestellt |
| **P2 – Babyphone** | Drei Bildschirmschoner (Dachshöhle, Tiefsee-Bullauge, Äffchen in der heißen Quelle) und zwei Träume für die Traumgläser (Roter Panda, Karussell) (31.12., #824, #826) | – | Karte | 🧪 Test `1.1.0-rc.49` |
| **P2 – Kameras** | Laufzeit des Livebilds pro Gerät einstellbar, Zeitgrenze für ein vergessenes Mikrofon an der Türklingel (01.01., #827, #828) | – | Karte | 🧪 Test `1.1.0-rc.49` |
| **P3 – Türklingel** | Code des Türassistenten in ein eigenes Paket umgezogen, ohne Änderung für Nutzer (31.12., #822) | – | Integration | 🧪 Test `1.1.0-rc.49` |
| **P2 – Türklingel** | Bild von Hand aufnehmen, auf Wunsch per Push oder Chat senden, Bilder verwalten, auch für Kameras (01.01., #829) | – | Integration, Karte | 🔵 In Arbeit |
| **P2 – Fehler** | Sprechen über Reolink-Kameras knackt und rauscht (01.01., #834, #836) | – | Integration, Karte | 🧪 Test `1.1.0-rc.50` |
| **P2 – Fehler** | Türassistent erkennt leise Kameramikrofone nicht (01.01., #833, #835) | – | Integration | 🧪 Test `1.1.0-rc.50` |
| **P2 – Fehler** | Klingelformular ohne Feldnamen seit rc.45 (01.01., #832) | – | Integration | 🧪 Test `1.1.0-rc.50` |
| **P2 – Türklingel** | Türassistent: Besuch live verfolgen, übernehmen oder beenden, einfachere Einrichtung, schnellere Antworten (31.12., #658, #702) | – | Integration, Karte | 🧪 Test `1.1.0-rc.45` |
| **P1 – Fehler** | Klingel und Kamera blieben mit Nabu-Casa-Stimmen stumm (31.12., #811, #812, auch 1.0.x) | – | Integration | 🧪 Test `1.1.0-rc.45` |
