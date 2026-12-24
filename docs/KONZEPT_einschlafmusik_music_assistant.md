# Konzept: Einschlafmusik über Music Assistant (Babyphone)

Stand 22.12.2026 · Idee Jan · **erst nach 1.0.0** (Jan 22.12.) · Folge zu #505/#507 (Klänge) und #509 (MP3-Ordner, media_player)

> **Umgesetzt**, mit zwei Abweichungen: Statt einer eigenen Quelle erweitert Music Assistant die Quelle „Lautsprecher“ (Suchfeld erscheint bei passenden Geräten). Cover fehlen, weil der Browser sie direkt bei den Musikdiensten laden würde.

## Ziel
Das Babyphone startet die Einschlafmusik auf einem Music-Assistant-Lautsprecher im Kinderzimmer (z. B. Echo Dot Mia/Ben über MA, AirPlay, Snapcast) – mit Playlists, Radio und Spotify aus der MA-Bibliothek, gesteuert von Timer, Ausblenden und „Bei Weinen leiser“.

## Warum MA statt nur media_player (#509)
- **Suche und Bibliothek:** `music_assistant.search` / `get_library` liefern Playlists, Alben, Radiosender aller Anbieter (Spotify, lokale Dateien, TuneIn) in einer Liste – ohne Medien-IDs zu kennen.
- **Abspielen per Name:** `music_assistant.play_media` mit `media_id: "Schlaflieder"`, `media_type: playlist`, `enqueue: replace`, optional `radio_mode` (endlos Ähnliches).
- **Gleiche Player wie im Haus:** Jans Echos laufen schon über MA (perecho4-Skill), Kinderzimmer-Echos sind als `media_player.*_2` vorhanden.

## Bedienung (Startdialog → Feineinstellungen → Einschlafmusik)
1. Quelle: **Klang** (#507) · **Eigene Musik** (#509) · **Music Assistant** (neu, nur sichtbar, wenn die Integration `music_assistant` geladen ist).
2. Lautsprecher: Auswahl nur MA-Player (Entitätsregister `platform: music_assistant`), die der Benutzer sehen darf.
3. Musik: Suchfeld + Ergebnisliste (Playlists zuerst, dann Radio, Alben) mit Cover; „Zufällig“ und „Endlos ähnliche Musik“ (radio_mode).
4. Lautstärke, Timer (15/30/60 min, aus), sanft ausblenden – wie bisher.

## Ablauf
- **Start:** `volume_set` (Startlautstärke) → `music_assistant.play_media` (enqueue replace) → optional `shuffle_set`.
- **Ausblenden:** letzte 60 s in Schritten `volume_set` nach unten, dann `media_stop`, alte Lautstärke wiederherstellen.
- **Bei Weinen leiser:** Lautstärke merken, auf 30 % senken; nach Alarmpause zurück. Optional „Bei Weinen stoppen“.
- **Babyphone stoppen:** Musik stoppen, Lautstärke zurück.
- **Kein Echo im Babyphone-Ton:** Der Lautsprecher ist ein anderes Gerät, die Echounterdrückung des Tablets wirkt nicht → Option „Weinerkennung während Musik weniger empfindlich“ bzw. Hinweis, den Lautsprecher nicht direkt neben das Tablet zu stellen. Messen am Gerät.

## Technik
- **Backend (neu, klein):** WS-Befehl `chatassistant/babyphone_music` (search/start/stop/duck) statt Diensteaufrufe aus der Karte, damit die Rechte stimmen: nur Stationen mit Babyphone-Sender, nur freigegebene Player, Kind-Konten nur, was die Eltern im Startdialog vorgegeben haben. Ruft intern `music_assistant.search`/`play_media` (return_response) und `media_player.*`.
- **Fallback:** Ohne MA nur #509 (media_player + Medien-ID).
- **Tests:** tests/ha mit gemocktem `music_assistant`-Dienst (Suche, Start, Ducking, Stopp, fehlende Rechte), Node-Tests für Dialog und Timer.

## Abgrenzung
- Keine eigene Musikverwaltung, keine Downloads, nichts gespeichert außer Auswahl (Player, Medien-URI, Lautstärke) pro Gerät.
- Umsetzung erst nach #509 (Karte belegt); als ein Codex-Issue (Karte + kleines Backend, Label karte).
