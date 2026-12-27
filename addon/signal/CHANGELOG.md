# Changelog

## 2026.12.1
- Empfangsmodus `JSON_RPC_RECEIVE_MODE=manual`: Die App holt Nachrichten nur noch ab, solange Home Assistant verbunden ist. Vorher konnten Nachrichten, die während eines HA-Neustarts oder Neuladens ankamen, verloren gehen; jetzt warten sie beim Signal-Server und kommen nach dem Wiederverbinden an.
- Wer die App als lokale Kopie (`/addons`) installiert hat, bekommt die Änderung nicht automatisch: `run.sh` von Hand übernehmen und die App neu bauen.

## 2026.12.0
- Watchdog-Prüfung (`http://[HOST]:[PORT:8080]/v1/about`) in `config.yaml` ergänzt.
- Übersetzungen (`translations/de.yaml`, `translations/en.yaml`) für Optionen und Portbeschreibung ergänzt.
