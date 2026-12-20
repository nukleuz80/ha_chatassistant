# Datenschutz im Diagnoseexport · Teilprüfung zu #409

Diese Prüfung betrifft den HA-Konfigurationseintrag und die Fehlerkategorien
in [diagnostics.py](../custom_components/chatassistant/diagnostics.py).
Sie trifft keine Aussage über den separaten Live-Diagnosekanal, die Speicherung,
Logs, WebSocket-Befehle, HTTP-Views, Dienste oder die Karte.

| Datenquelle | Verhalten im Export | Beleg |
| --- | --- | --- |
| `entry.data` und `entry.options` | `_diagnostic_flags` übernimmt ausschließlich boolesche Werte aus `_DIAGNOSTIC_FLAGS`. Unbekannte Schlüssel und verschachtelte Konfigurationen entfallen vollständig. | `test_diagnostics_exports_only_reviewed_boolean_settings` |
| Externe URL | `url_provider` liefert eine Anbieterklasse. Die URL fehlt in beiden exportierten Einstellungsblöcken. | `test_diagnostics_redacts_all_sensitive_fields` |
| Messenger- und Telefonfehler | `_error_category` ordnet Ausnahmen vom Typ `TimeoutError` und `ConnectionError` den Klassen `timeout` und `connection` zu. Sonstige Fehler einschließlich Freitext ergeben `error`. Die Zähler bleiben erhalten. | `test_diagnostics_omits_provider_messages` |

Die [Tests](../tests/ha/test_diagnostics.py) verwenden synthetische Daten.
Für neue Diagnoseoptionen muss die Positivliste ausdrücklich erweitert werden.
Bei der Auswertung des Exports ist zu beachten, dass fehlende Optionen
keinen Rückschluss auf ihren tatsächlichen Wert erlauben.
