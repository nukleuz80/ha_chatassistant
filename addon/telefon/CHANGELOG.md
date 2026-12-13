# Changelog

## 2026.12.7
- PJSIP-AOR `ca` für WebSocket-Karten gehärtet: `max_contacts = 5`, `remove_existing = yes` und `remove_unavailable = yes` (`qualify_frequency = 0` bleibt wegen schlafender WS-Tabs).

## 2026.12.6
- Watchdog-Prüfung (`tcp://[HOST]:5038`) in `config.yaml` ergänzt (`host_network: true` bleibt wegen SIP/RTP erforderlich).
- Vollständige Übersetzungen (`translations/de.yaml`, `translations/en.yaml`) für alle Konfigurationsoptionen ergänzt.
