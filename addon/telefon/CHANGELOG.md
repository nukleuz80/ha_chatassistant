# Changelog

## 2026.12.7
- PJSIP-AOR `ca` für WebSocket-Karten gehärtet: `max_contacts = 5`, `remove_existing = yes` und `remove_unavailable = yes` (`qualify_frequency = 0` bleibt wegen schlafender WS-Tabs).
- Alpine-3.22-Paketversionen im `Dockerfile` gepinnt (`asterisk=20.11.1-r6`, `asterisk-srtp=20.11.1-r6`, `jq=1.8.2-r0`, Base-Image `3.22` in `build.yaml`).
- Hinweis für Integration/Automationen: Bei AMI-Ausfall der Telefon-App lautet `error` nun `ami_unreachable` (statt `unreachable`), getrennt von `fritz_unreachable`.

## 2026.12.6
- Watchdog-Prüfung (`tcp://[HOST]:5038`) in `config.yaml` ergänzt (`host_network: true` bleibt wegen SIP/RTP erforderlich).
- Vollständige Übersetzungen (`translations/de.yaml`, `translations/en.yaml`) für alle Konfigurationsoptionen ergänzt.
