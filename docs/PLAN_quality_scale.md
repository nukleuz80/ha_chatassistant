# ChatAssistant auf dem Weg von Bronze zu Platin

Stand der Codeprüfung ist `origin/main` bei `cb2cb6a12e94`. ChatAssistant wird als Custom Integration über HACS oder manuell installiert (`hacs.json:2–6`, `wiki/Installation-und-Einrichtung.md:14–29`). Die Stufen dienen hier als interne Abnahmekriterien. Eine Einstufung durch Home Assistant setzt dessen Core-Review voraus. [Home Assistant Quality Scale](https://www.home-assistant.io/docs/quality_scale/) · [Stufen und Custom Integrations](https://contributors.home-assistant.io/core/quality-scale/tiers/#custom)

## Ist-Stand

Die offizielle Liste umfasst 20 Bronze-, 10 Silber-, 21 Gold- und 3 Platin-Regeln. Die Stufen bauen aufeinander auf. „Teilweise“ bedeutet, dass es bereits eine Umsetzung für einen Teil der Regel gibt. „Fehlt“ bezeichnet ein fehlendes Regelmerkmal. Beides ergibt im YAML `todo`. `exempt` steht für eine begründete Ausnahme. Die Spalte „Was fehlt“ verweist auf die Umsetzungspakete unten. Python-, JSON- und Asset-Pfade ohne Verzeichnis sind relativ zu `custom_components/chatassistant/`, alle übrigen Pfade relativ zum Repository. [Offizielle Regelliste](https://contributors.home-assistant.io/core/quality-scale/rules/) · [Dateiformat und Ausnahmen](https://contributors.home-assistant.io/core/quality-scale/quality-scale-file/)

### Bronze

| Regel | Status | Beleg im Code oder in der Doku | Was fehlt |
| --- | --- | --- | --- |
| `action-setup` | teilweise | `__init__.py:116–121` und `services.py:264–308` registrieren die regulären Aktionen global. `__init__.py:207–209` startet den Wochenrückblick pro Entry. Dessen Aktion wird in `weekly_review.py:120–129` registriert und in `weekly_review.py:142–148` beim Unload entfernt. | Wochenrückblick global registrieren und den Aufruf an den geladenen Entry delegieren (B2). |
| `appropriate-polling` | teilweise | `manifest.json:28–29` und `websocket.py:712–740` belegen den Push-Pfad. `friend_manager.py:42–50` fragt die Erreichbarkeit alle fünf Minuten ab. `messenger/matrix.py:515–545` nutzt Long Polling und Backoff. `messenger/signal_cli.py:389–436` hat einen WebSocket-Empfangspfad mit regelmäßiger Kontoprüfung vor dem Verbinden. | Intervalle, Timeouts und Backoff für aktive Abfragen je Adapter begründen und mit Uhr-/Transport-Mocks prüfen (B4). |
| `brands` | teilweise | `manifest.json:2–3`, `brand/icon.svg:1` und `brand/logo.svg:1` belegen Domain und lokale Assets. PNG-Varianten sind im gleichen Ordner versioniert. Hassfest meldet beide SVGs als nicht verwendete Brand-Dateien. | Lokale PNG-Paketierung und SVG-Referenzen prüfen (B3). Für Custom Integrations sind seit HA 2026.3 gebündelte Assets vorgesehen. Der Brands-Repo-Eintrag wäre erst bei einem Core-Beitrag erforderlich. [Regel](https://contributors.home-assistant.io/core/quality-scale/brands/) · [Brands-Repository](https://github.com/home-assistant/brands#custom-integrations) · [Hassfest-Lauf](https://github.com/nukleuz80/ha_chatassistant/actions/runs/49126456310/job/151119235036) |
| `common-modules` | teilweise | `sensor.py:83–112` definiert eine Sensorbasis. Dieselbe Hub-Geräteidentität und Namenskonvention liegen u. a. in `binary_sensor.py:96–115`, `select.py:27–41` und `switch.py:75–95`. `session_manager.py:244–270` verwaltet den gemeinsamen Push-Zustand. | Gemeinsames Geräte- und Namensverhalten für die Plattformen in `entity.py` bündeln. Ein `coordinator.py` wird relevant, falls ein HA-Datenkoordinator eingeführt wird (B5). |
| `config-flow` | teilweise | `manifest.json:20`, `config_flow.py:391–437` und `config_flow.py:471–502` belegen UI-Einrichtung, getrennte Optionen und übersetzte Schritte. Die beiden Einrichtungsfelder haben Schrittbeschreibungen, aber keine feldbezogenen `data_description`-Einträge (`strings.json:12–25`). | Feldbeschreibungen für Platz und Ansicht in DE/EN ergänzen und mit den UI-Einstiegspfaden abgleichen (B1). |
| `config-flow-test-coverage` | teilweise | `tests/ha/test_live_setup_wizard.py:24–68` und `tests/ha/test_live_dashboard_setup.py:32–65` prüfen erfolgreiche Flows. Fehler- und Abbruchzweige liegen u. a. in `config_flow.py:353–387` und `config_flow.py:2094–2187`. Lokaler Messwert siehe Testabdeckung unten. | Den gesamten Config Flow einschließlich Wiederholung nach Fehler, Abbruch, Deduplizierung, Import sowie die Optionspfade im selben Modul abdecken (B1, B4). |
| `dependency-transparency` | teilweise | `manifest.json:4–34` weist HA- und PyPI-Abhängigkeiten aus. `.github/workflows/ci.yml:94–108` installiert diese Pakete für Tests. Quellen und PyPI-Veröffentlichungen sind auffindbar. | Für die eingesetzten Releases prüfen und dokumentieren, welche Upstream-CI öffentlich baut und veröffentlicht. Optionale Container-Images separat erfassen (B3). [Regel](https://contributors.home-assistant.io/core/quality-scale/dependency-transparency/) · [fritzconnection](https://pypi.org/project/fritzconnection/) · [segno](https://pypi.org/project/segno/) · [Telethon](https://pypi.org/project/Telethon/) |
| `docs-actions` | teilweise | `wiki/Dienste-und-Ereignisse.md:5–167` beschreibt acht Aktionen. `services.yaml:67–69` und `services.yaml:194–203` deklarieren zusätzlich `weekly_review` und `test_doorbell`. | Beide fehlenden Referenzeinträge in DE/EN einschließlich Admin-Recht, Feldern und Rückgabe ergänzen (B3). |
| `docs-conditions` | nicht zutreffend (`exempt`) | `__init__.py:61–66` und `__init__.py:116–121` registrieren Plattformen und Aktionen. Das Beispiel in `wiki/Automationen-und-Beispiele.md:233–249` nutzt native HA-Automationsbausteine. Die Integration stellt keinen eigenen Condition-Typ bereit. | Ausnahme für eigene Conditions begründen. |
| `docs-high-level-description` | erfüllt | `README_de.md:24–40` und `README.md:24–40` erklären Zweck, Einsatz und die Rolle von HA und Karte. | — |
| `docs-installation-instructions` | erfüllt | `README_de.md:68–92` und `README.md:68–92` führen durch Installation und Einrichtung. `wiki/Installation-und-Einrichtung.md:5–41` dokumentiert Voraussetzungen und Kartenplatzierung. | — |
| `docs-removal-instructions` | fehlt | `wiki/Installation-und-Einrichtung.md:43–49` beschreibt das Entfernen alter Kartenressourcen beim Upgrade. `wiki/Entitäten-und-Speicher.md:37–62` listet Datenorte auf. Der Ablauf zur vollständigen Entfernung fehlt. | DE/EN-Anleitung für Entry, Karte bzw. Dashboard, HACS/manuelle Dateien, optionale Add-ons und bewusstes Behalten oder Entfernen lokaler Daten (B3). |
| `docs-triggers` | nicht zutreffend (`exempt`) | `session_manager.py:1799–1809` und `websocket_xplora.py:307–317` senden Bus-Ereignisse. `wiki/Automationen-und-Beispiele.md:161–175` zeigt den generischen HA-Ereignisauslöser. Eigene HA-Trigger-Plattformen oder Trigger-Definitionen sind im Integrationspaket nicht vorhanden. | Ausnahme für eigene Trigger begründen. Bus-Ereignisse bleiben in der Aktions- und Automationsdoku referenziert. |
| `entity-event-setup` | erfüllt | `sensor.py:104–112`, `sensor.py:178–187`, `sensor.py:245–253`, `binary_sensor.py:134–142`, `binary_sensor.py:219–228`, `binary_sensor.py:272–276`, `select.py:58–64` und `switch.py:120–124` binden Listener über `async_added_to_hass` und `async_on_remove`. Plattform-Listener nutzen `entry.async_on_unload` (`binary_sensor.py:87–90`, `switch.py:65–66`). | — |
| `entity-unique-id` | erfüllt | `sensor.py:130`, `sensor.py:156`, `sensor.py:176`, `sensor.py:232`, `binary_sensor.py:104`, `binary_sensor.py:173`, `binary_sensor.py:242`, `select.py:39` und `switch.py:89` setzen deterministische IDs aus Entry und, wo nötig, Objektkennung. | — |
| `has-entity-name` | erfüllt | `sensor.py:83–86`, `binary_sensor.py:93–98`, `binary_sensor.py:156–166`, `binary_sensor.py:231–236`, `select.py:27–33` und `switch.py:75–80` setzen `_attr_has_entity_name`. Konkrete Entitäten verwenden Übersetzungsschlüssel und teilweise Platzhalter. | — |
| `runtime-data` | fehlt | `__init__.py:69–96`, `__init__.py:138–155`, `websocket.py:67–74`, `services.py:110–116` und `diagnostics.py:95–101` verwenden den Domain-Speicher für Laufzeitobjekte. | Typisiertes `ConfigEntry.runtime_data` einführen. Globale Registrierungen und langlebige Zugriffe beim Reload berücksichtigen (B6). |
| `test-before-configure` | teilweise | `config_flow.py:398–429` richtet den lokalen Hub ohne externe Zugangsdaten ein. Die optionalen Einstellungen prüfen Telefon und Telefonbücher (`config_flow.py:1033–1053`), WAHA (`config_flow.py:1820–1834`), neue Matrix-/Discord-Zugangsdaten (`config_flow.py:1881–1896`, `config_flow.py:1939–1966`) sowie den Signal-Endpunkt (`config_flow.py:2007–2027`). Bei wiederverwendeter Matrix-/Discord-Sitzung wird direkt gespeichert. | Ausnahme für die lokale Ersteinrichtung begründen. Pro optionalem Dienst festlegen, welche Aktivierung oder Änderung eine erneute, nebenwirkungsarme Vorabprüfung erfordert (B4). [Regel](https://contributors.home-assistant.io/core/quality-scale/test-before-configure/) |
| `test-before-setup` | fehlt | `__init__.py:138–187` lädt lokale Daten und startet Komponenten. `messenger/__init__.py:589–603` startet optionale Adapter im Hintergrund und protokolliert Fehler. Telefonie startet beim Konfigurieren des Managers (`telephony.py:310–328`). Ein Setup-Fehlerpfad mit den HA-Config-Entry-Ausnahmen fehlt. | Kritische Voraussetzungen des lokalen Entries und modulbezogene Fehler getrennt behandeln. Fehlerfälle und Aufräumen bei abgebrochenem Setup prüfen (B4). [Regel](https://contributors.home-assistant.io/core/quality-scale/test-before-setup/) |
| `unique-config-entry` | erfüllt | `manifest.json:36` setzt `single_config_entry`. `config_flow.py:417–437` setzt die Domain als Unique ID und bricht doppelte Anlage in beiden Einstiegspfaden ab. | — |

### Silber

| Regel | Status | Beleg im Code oder in der Doku | Was fehlt |
| --- | --- | --- | --- |
| `action-exceptions` | teilweise | `services.py:110–125` und `services.py:231–246` nutzen HA-Ausnahmen. `services.py:202–205` verwirft die Rückgabe des Zusammenfassungs-Handlers, auch wenn dieser wegen deaktivierter KI oder leerem Text ohne Ergebnis endet (`session_manager.py:829–846`). `doorbell.py:526–551` wirft bei fehlendem Profil, gibt Ergebnisse des Push-Zweigs aber strukturiert zurück. | Alle Aktionen durch HA-Service-Tests prüfen. Ungültige Eingaben, tatsächliche Laufzeitfehler und dokumentierte Teilergebnisse eindeutig behandeln (S2). |
| `config-entry-unloading` | teilweise | `__init__.py:194–229` hängt Listener und Plattformen ab und stoppt Manager. `messenger/__init__.py:589–614` startet Adapteraufgaben außerhalb des Entries und speichert deren Start-Handles nicht. Der SessionManager überlebt einen Reload absichtlich (`session_manager.py:4219–4244`). | Rennen zwischen Start, Stopp und Reload schließen. Tasks, Verbindungen und Subscriptions einschließlich Fehler beim Teilstart prüfen (S1). |
| `docs-configuration-parameters` | teilweise | `wiki/Einstellungen.md:8–45`, `wiki/Einstellungen.md:158–285` und `wiki/Settings.md:8–45` dokumentieren viele Optionen. Im Menü stehen zusätzlich Kameras, Wochenrückblick und Xplora-Freigaben (`config_flow.py:481–502`). | Optionsmenü und alle sichtbaren Felder gegen DE/EN abgleichen. Fehlende beziehungsweise veraltete Abschnitte nachziehen (S4). |
| `docs-installation-parameters` | erfüllt | `config_flow.py:311–387` und `config_flow.py:417–429` fragen nur Platz und gegebenenfalls Dashboard-Ansicht ab. `wiki/Installation-und-Einrichtung.md:31–41` und `wiki/Installation-and-Setup.md:31–41` erklären diese Auswahl. | — |
| `entity-unavailable` | teilweise | `binary_sensor.py:183–196` liefert beim Freund einen Erreichbarkeitszustand. Beim Telefon meldet `binary_sensor.py:245–269` `unavailable` bei deaktivierter Option und `off` beim fehlenden verbundenen Zustand. | Für beide Verbindungssensoren zwischen messbarem „offline“ und unbekanntem Zustand unterscheiden, z. B. vor dem ersten Check. Verhalten für Konfigurationsentitäten bei Disconnect testen (S2). |
| `integration-owner` | erfüllt | `manifest.json:17–19` nennt einen Code Owner. Der Maintainer hat das Vorhaben in #121 eröffnet. | — |
| `log-when-unavailable` | teilweise | `telephony.py:184–207` loggt bei jedem Auth-Fehler einen Warnhinweis und bei Unerreichbarkeit Debug-Ausgaben. `messenger/__init__.py:596–603` loggt Startfehler. | Je Adapter einen redigierten Logeintrag beim Zustandswechsel und bei Wiederherstellung, mit Tests gegen Wiederholungen und Inhalte im Log (S2). |
| `parallel-updates` | fehlt | Die Plattformmodule `sensor.py:45–51`, `binary_sensor.py:32–38`, `select.py:17–25` und `switch.py:20–28` setzen kein `PARALLEL_UPDATES`. `switch.py:112–118` und `select.py:51–56` haben schreibende Aktionen. | Für Plattformen explizit bewerten. Bei reinen Leseplattformen `0`, bei `select` und `switch` das passende Limit anhand der Aktionen festlegen (S2). [Regel](https://contributors.home-assistant.io/core/quality-scale/parallel-updates/) |
| `reauthentication-flow` | fehlt | `config_flow.py:409–437` bietet Einrichtung und OptionsFlow. Optionen für vorhandene Sitzungen gibt es etwa in `config_flow.py:1876–1893` und `config_flow.py:1939–1966`. `telephony.py:192–207` reagiert auf Auth-Fehler mit Retry. Es gibt keinen `async_step_reauth`. | Ablauf pro betroffenem Adapter starten, bestehende Sitzung erst nach erfolgreicher Prüfung austauschen und denselben Entry behalten (S3). |
| `test-coverage` | teilweise | `tests/ha/conftest.py:9–22` lädt das Backend in der HA-Testinstanz. `.github/workflows/ci.yml:82–108` führt diese Tests aus. Lokaler Messwert siehe Testabdeckung unten. | Über 95 % Zeilenabdeckung **pro Python-Modul** nachweisen und die CI darauf prüfen lassen (S4). [Regel](https://contributors.home-assistant.io/core/quality-scale/test-coverage/) |

### Gold

| Regel | Status | Beleg im Code oder in der Doku | Was fehlt |
| --- | --- | --- | --- |
| `devices` | teilweise | `sensor.py:93–102` und `binary_sensor.py:107–115` legen den Hub über `(DOMAIN, entry_id)` an. Auch Freund, Telefon und Station-Schalter sind dem Hub zugeordnet (`binary_sensor.py:179–181`, `binary_sensor.py:242–243`, `switch.py:92–95`). | Dem Hub `DeviceEntryType.SERVICE` geben und entscheiden, ob einzelne modulbezogene Objekte eigene Geräte brauchen (G1). [Regel](https://contributors.home-assistant.io/core/quality-scale/devices/) |
| `diagnostics` | teilweise | `diagnostics.py:75–92` und `diagnostics.py:95–163` liefern einen Entry-Export mit Redigierung. `tests/ha/test_diagnostics.py:30–88` und `tests/ha/test_live_diagnostics.py:39–64` prüfen sensible Daten bzw. den separaten Admin-WebSocket. `diagnostics.py:154` behandelt `connected` als Methode, obwohl `telephony.py:347–350` eine Property definiert. | Telefonstatus über einen echten Manager testen und korrigieren. Exportdaten auf sichere Felder und feste Fehlercodes begrenzen (G2). |
| `discovery` | nicht zutreffend (`exempt`) | `manifest.json:20–36` enthält keine Discovery-Konfiguration. Der lokale Hub entsteht im UI (`config_flow.py:417–429`), Messenger erfordern gezielte Konto- bzw. Endpunktwahl (z. B. `config_flow.py:1866–1893`). Das Telefon-Add-on hat eine eigene Einrichtung (`addon/telefon/DOCS.md:3–24`). | Ausnahme für den lokalen Dienst begründen. Bei späterer Discovery für einen optionalen Adapter erneut prüfen. |
| `discovery-update-info` | nicht zutreffend (`exempt`) | `manifest.json:20–36` und `config_flow.py:417–437` zeigen keinen Discovery-Pfad. Adressen optionaler Module werden z. B. in `config_flow.py:994–1026` als Optionen bearbeitet. | Ausnahme begründen, da es keinen per Discovery aktualisierbaren Entry-Endpunkt gibt. |
| `docs-data-update` | teilweise | `wiki/Entitäten-und-Speicher.md:37–62` beschreibt Speicherorte. `sensor.py:104–112`, `friend_manager.py:42–50` und `__init__.py:194–205` zeigen Ereignisse, Erreichbarkeitsabfrage und Wartungstimer. | DE/EN erklären, wodurch und wie oft Zustände je Modul aktualisiert werden und wann Daten nur lokal zwischengespeichert sind (G3). |
| `docs-examples` | erfüllt | Die DE/EN-Automationsseiten zeigen vollständige Beispiele, etwa Klingel, Rundruf und Fernseherpause (`wiki/Automationen-und-Beispiele.md:161–210`, `wiki/Automationen-und-Beispiele.md:249–265`, `wiki/Automations-and-Examples.md:159–209`). | Fehlende Referenzen für einzelne Aktionen sind in `docs-actions` erfasst. |
| `docs-known-limitations` | teilweise | `wiki/Installation-und-Einrichtung.md:5–12` nennt Browser-Voraussetzungen, `wiki/Fehlerbehebung-und-FAQ.md:19–35` Netzwerk- und Transkriptionsgrenzen, `wiki/Messenger-Module.md:10–24` Unterschiede der Messenger. | Bekannte Grenzen je Modul auffindbar zusammenführen und zu den Details verlinken (G3). |
| `docs-supported-devices` | teilweise | `README_de.md:159–197` und `wiki/Türklingel.md:5–9` nennen FRITZ!Box, Xplora und Kameraquellen. `addon/telefon/DOCS.md:41–42` dokumentiert SIP-Anbieter. | DE/EN-Übersicht für Geräte, Anbieter und Voraussetzungen, mit Unterscheidung zwischen direkter Anbindung und über HA genutzten Entitäten (G3). |
| `docs-supported-functions` | teilweise | `README_de.md:115–127` und `wiki/Messenger-Module.md:89–102` beschreiben Hauptfunktionen, `wiki/Entitäten-und-Speicher.md:8–35` einen Teil der Entitäten. Die Plattformliste enthält auch `select` (`__init__.py:61–66`, `select.py:17–41`). | Entitäten, Aktionen, Module und Voraussetzungen aus einer Übersicht erreichbar machen und mit dem Code abgleichen, einschließlich Präsenz-Auswahl (G3). |
| `docs-troubleshooting` | erfüllt | `wiki/Fehlerbehebung-und-FAQ.md:5–57` und `wiki/Troubleshooting-and-FAQ.md:5–57` führen bei häufigen Netzwerk-, Browser-, Telefon- und Messenger-Problemen von Symptom zu Vorgehen. | Neue Reparatur- und Diagnosepfade in G2 verlinken. |
| `docs-use-cases` | erfüllt | `README_de.md:33–40` und `README.md:33–40` beschreiben typische Einsatzfälle. `wiki/Automationen-und-Beispiele.md:178–213` und `wiki/Automationen-und-Beispiele.md:233–265` konkretisieren sie. | — |
| `dynamic-devices` | teilweise | `binary_sensor.py:58–90` fügt Freund-Entitäten und `switch.py:20–66` Stationsschalter während des Betriebs hinzu. Beide gehören zum Hub (`binary_sensor.py:179–181`, `switch.py:92–95`). | Gerätebegriff entscheiden. Bei einem festen Hub die offizielle Ausnahme begründen. Falls separat verwaltete Geräte vorgesehen sind, deren Registrierung ohne Reload nachweisen (G1). |
| `entity-category` | fehlt | `select.py:27–55` bietet Hub-Präsenz als Einstellung. `binary_sensor.py:231–269` liefert Verbindungsdiagnose. Beide deklarieren keine `EntityCategory`. | Konfigurations- und Diagnose-Entitäten klassifizieren, primäre Bedienentitäten regulär lassen und Registry-Wirkung prüfen (G1). |
| `entity-device-class` | teilweise | `binary_sensor.py:163–166` und `binary_sensor.py:234–236` deklarieren `CONNECTIVITY`. `sensor.py:231–235` nutzt `DURATION` für Gesprächszeiten. Der Klingelsensor hat aktuell nur Name und Icon (`binary_sensor.py:93–104`). | Restliche Entitäten einzeln gegen HA-Klassen abgleichen und fachlich begründen, wo keine passende Klasse existiert (G1). |
| `entity-disabled-by-default` | teilweise | `binary_sensor.py:169–176` entscheidet über den Standard anhand der Freundesfreigabe. `sensor.py:59–78` erzeugt Statistik-Sensoren erst bei Aktivierung der Option. | Prüfen, welche sekundären oder sensiblen Entitäten zusätzlich einen Registry-Standard brauchen. Bestehende Nutzerentscheidungen schützen (G1). |
| `entity-translations` | erfüllt | `sensor.py:123–124`, `sensor.py:170–171`, `sensor.py:231–232`, `binary_sensor.py:163–175`, `switch.py:78–90` und `select.py:30–40` nutzen Schlüssel. Namen, Platzhalter und Select-Werte sind in `strings.json:625–681`, `translations/de.json:625–681` und `translations/en.json:625–681` hinterlegt. | — |
| `exception-translations` | teilweise | `services.py:110–125` und `weekly_review.py:175–182` nutzen Übersetzungsschlüssel. `config_flow.py:355–372` verarbeitet Fehlercodes aus dem Exception-Text. `dashboard_setup.py:64–74` und `dashboard_setup.py:112–126` übergeben sie als Text an `HomeAssistantError`. | Nutzerseitige Fehler systematisch auf stabile Codes und Übersetzungen prüfen, dabei WebSocket-Vertrag erhalten (G2). |
| `icon-translations` | teilweise | `icons.json:2–31` definiert einige Aktions-Icons und das Icon des Ruheschalters. `sensor.py:123–124`, `binary_sensor.py:96–98` und `select.py:30–32` setzen weitere Icons in Python. | Entitäts-Icons nach `icons.json` übertragen und Zustandsvarianten prüfen (G1). |
| `reconfiguration-flow` | fehlt | `config_flow.py:311–387` und `config_flow.py:398–429` fragen Kartenplatzierung bei der Einrichtung ab. `config_flow.py:443–449` bietet sie später als Option an. Ein `async_step_reconfigure` fehlt. | Den lokalen Setup-Schritt beim gleichen Entry erneut aufrufen können. Validierung und Kartenplatzierung aus dem OptionsFlow wiederverwenden (G2). |
| `repair-issues` | fehlt | `messenger/__init__.py:596–603` meldet Startfehler über Modulstatus und Logs. `telephony.py:192–207` nutzt Retry und Warnung. Keine dieser Stellen erzeugt einen Eintrag in der HA-Issue-Registry. | Für dauerhaft vom Benutzer behebbare Fehler Reparaturen mit sicheren Meldungen anlegen und nach Behebung löschen (G2). |
| `stale-devices` | teilweise | `binary_sensor.py:77–85` und `switch.py:51–63` räumen veraltete Registry-Entitäten auf. Geräteidentität ist der gemeinsame Hub (`sensor.py:93–102`). Eine Bereinigung eigener Modulgeräte ist deshalb im aktuellen Modell nicht vorhanden. | Mit `dynamic-devices` entscheiden. Bei einem festen Hub `exempt` begründen. Bei eigenen Geräten Entfernung, Berechtigungen und kurze Ausfälle getrennt testen (G1). |

### Platin

| Regel | Status | Beleg im Code oder in der Doku | Was fehlt |
| --- | --- | --- | --- |
| `async-dependency` | teilweise | `messenger/telegram_user.py:74–96` und `messenger/telegram_user.py:244–249` importieren Telethon per Executor und verwenden die Async-Schnittstelle. `phonebook.py:110–128` verwendet synchrones `fritzconnection`, ausgelagert in `phonebook.py:473–484` und `phonebook.py:553–565`. | Asynchrone TR-064-Alternative oder eine geeignete HA-Schnittstelle evaluieren. Last, Fehlerverhalten und bestehende Konfiguration absichern (P1). |
| `inject-websession` | teilweise | WAHA, Matrix, Signal und Discord nutzen die HA-Session bereits (`messenger/whatsapp_waha.py:230–243`, `messenger/matrix.py:266–276`, `messenger/signal_cli.py:164–173`, `messenger/discord.py:211–222`). CardDAV verwendet sie ebenfalls (`phonebook.py:296–307`). Der synchrone TR-064-Client in `phonebook.py:110–128` nutzt diese Session nicht. | Beim Wechsel des TR-064-Clients HA-Session injizieren und Eigentümerschaft testen. Telethon und AMI auf ihren eigenen Nicht-HTTP-Transporten belassen (P1). |
| `strict-typing` | fehlt | `__init__.py:138–155` nutzt unparametrisiertes `ConfigEntry` und einen Domain-Dict-Zugriff. `config_flow.py:343–347` nutzt `type: ignore`. `messenger/base.py:445–459` liefert einen Dictionary-Vertrag mit `Any`. `ruff.toml:1–9` und `.github/workflows/ci.yml:36–81` zeigen Linting, keinen strikten Typcheck. | Striktes mypy in CI einführen, zentrale Verträge typisieren und fehlende Typen für verwendete Bibliotheks-APIs schließen (P2). |

## Entwurf für `quality_scale.yaml`

Der Entwurf bildet den Ist-Stand der Tabellen ab. Im Repository existiert bereits die Statusdatei aus dem Bronze-Vorhaben. Der Abgleich erfolgt in dessen Folgearbeit (`quality_scale.yaml:1–39`, `docs/bronze_plan.md:1–9`). Die Home-Assistant-Regeln für das Mapping stehen in der [Dateiformat-Referenz](https://contributors.home-assistant.io/core/quality-scale/quality-scale-file/).

```yaml
rules:
  # Bronze
  action-setup:
    status: todo
    comment: >-
      Der Wochenrückblick wird beim Entry-Start registriert.
  appropriate-polling:
    status: todo
    comment: >-
      Freunde-Ping, Matrix-Long-Polling und Signal-Empfang noch je Adapter bewerten.
  brands:
    status: todo
    comment: >-
      Lokale PNGs sind vorhanden. Hassfest-Warnungen zu SVGs und die Paketierung für Custom prüfen.
  common-modules:
    status: todo
    comment: >-
      Die Sensorbasis und wiederholte Hub-Geräteattribute über Plattformen hinweg bündeln.
  config-flow:
    status: todo
    comment: >-
      UI-Einrichtung vorhanden. Feldbeschreibungen für Platz und Ansicht ergänzen.
  config-flow-test-coverage:
    status: todo
    comment: >-
      Setup-, Abbruch- und Fehlerpfade einschließlich der Moduloptionen vollständig prüfen.
  dependency-transparency:
    status: todo
    comment: >-
      PyPI und Quellen belegt. Öffentliche Build- und Release-Prozesse upstream nachweisen.
  docs-actions:
    status: todo
    comment: >-
      Wochenrückblick und Türklingel-Test in der DE- und EN-Referenz ergänzen.
  docs-conditions:
    status: exempt
    comment: >-
      ChatAssistant stellt keine eigenen HA-Condition-Typen bereit.
  docs-high-level-description:
    status: done
    comment: >-
      README und README_de beschreiben Dienst, Zielgruppe und Einsatz.
  docs-installation-instructions:
    status: done
    comment: >-
      DE und EN bieten Voraussetzungen und Schritte für Installation und Einrichtung.
  docs-removal-instructions:
    status: todo
    comment: >-
      Integrierte Anleitung für Deinstallation, optionale Add-ons und Daten fehlt.
  docs-triggers:
    status: exempt
    comment: >-
      ChatAssistant sendet Bus-Ereignisse. Automationen nutzen dafür den allgemeinen HA-Ereignisauslöser.
  entity-event-setup:
    status: done
    comment: >-
      Entitäten registrieren und lösen Listener im HA-Entitätslebenszyklus.
  entity-unique-id:
    status: done
    comment: >-
      Alle Plattformen setzen stabile IDs auf Basis des Entry.
  has-entity-name:
    status: done
    comment: >-
      Alle Entitäten setzen has_entity_name direkt oder über ihre Basisklasse.
  runtime-data:
    status: todo
    comment: >-
      Entry-gebundene Manager und Stores aus dem Domain-Speicher in runtime_data verschieben.
  test-before-configure:
    status: todo
    comment: >-
      Die lokale Anlage benötigt keinen Endpunkt. Optionale Prüfungen bei Aktivierung vereinheitlichen.
  test-before-setup:
    status: todo
    comment: >-
      Kritische Voraussetzungen und Fehlerpfade des Entries vor Abschluss prüfen.
  unique-config-entry:
    status: done
    comment: >-
      Manifest und Flow verhindern doppelte ChatAssistant-Entries.

  # Silver
  action-exceptions:
    status: todo
    comment: >-
      Fehlervertrag für alle Aktionen und dokumentierte Teilergebnisse absichern.
  config-entry-unloading:
    status: todo
    comment: >-
      Unload existiert. Parallelen Adapterstart und laufende Aufgaben beim Reload absichern.
  docs-configuration-parameters:
    status: todo
    comment: >-
      Optionen in DE und EN mit dem vollständigen Menü und seinen Eingabefeldern abgleichen.
  docs-installation-parameters:
    status: done
    comment: >-
      Platzierung und Ansicht sind im DE- und EN-Setup erklärt.
  entity-unavailable:
    status: todo
    comment: >-
      Offline und unbekannter Zustand sind für alle betroffenen Zustände noch abzugleichen.
  integration-owner:
    status: done
    comment: >-
      Das Manifest nennt einen aktiven Code Owner.
  log-when-unavailable:
    status: todo
    comment: >-
      Redigierte Übergangslogs pro Adapter ohne Wiederholungen ergänzen.
  parallel-updates:
    status: todo
    comment: >-
      Plattformlimits für Entitätsupdates und -aktionen explizit setzen.
  reauthentication-flow:
    status: todo
    comment: >-
      Authentifizierungsfehler sollen einen Flow für das betroffene Modul auslösen.
  test-coverage:
    status: todo
    comment: >-
      Mehr als 95 Prozent Zeilenabdeckung in jedem Integrationsmodul nachweisen.

  # Gold
  devices:
    status: todo
    comment: >-
      Die Entitäten gehören zum Hub. Die Kennzeichnung als Service-Gerät fehlt.
  diagnostics:
    status: todo
    comment: >-
      HA-Export vorhanden. Telestatus und Datenminimierung des Exports nachprüfen.
  discovery:
    status: exempt
    comment: >-
      Der lokale Hub hat keinen auffindbaren Dienstendpunkt. Optionale Adapter werden gezielt eingerichtet.
  discovery-update-info:
    status: exempt
    comment: >-
      Der Entry hat keinen Netzwerkendpunkt, der von einem Discovery-Pfad aktualisiert werden kann.
  docs-data-update:
    status: todo
    comment: >-
      Aktualisierungsquellen, Intervalle und lokale Speicherung pro Modul erklären.
  docs-examples:
    status: done
    comment: >-
      Die DE- und EN-Wikis zeigen vollständige Automationsbeispiele.
  docs-known-limitations:
    status: todo
    comment: >-
      Bekannte Grenzen aus Installation, Messenger-Seiten und FAQ zusammenführen.
  docs-supported-devices:
    status: todo
    comment: >-
      Übersicht zu Geräten, Anbietern und angebundenen HA-Entitäten vervollständigen.
  docs-supported-functions:
    status: todo
    comment: >-
      Funktions-, Entitäts- und Aktionsübersicht mit dem Backend abgleichen.
  docs-troubleshooting:
    status: done
    comment: >-
      DE- und EN-FAQ dokumentieren Symptome, Ursachen und Abhilfe.
  docs-use-cases:
    status: done
    comment: >-
      README und Wiki erläutern Einsatzfälle für Haushalt und Automationen.
  dynamic-devices:
    status: todo
    comment: >-
      Entitäten erscheinen dynamisch. Gerätebegriff für Freund und Station im Hub-Modell klären.
  entity-category:
    status: todo
    comment: >-
      Passende Diagnose- und Konfigurationskategorien zuweisen.
  entity-device-class:
    status: todo
    comment: >-
      Vorhandene Connectivity- und Duration-Klassen um einen vollständigen Abgleich ergänzen.
  entity-disabled-by-default:
    status: todo
    comment: >-
      Registry-Standard für sekundäre und sensible Entitäten vollständig bewerten.
  entity-translations:
    status: done
    comment: >-
      Übersetzungsschlüssel und Platzhalter sind in strings.json und DE/EN vorhanden.
  exception-translations:
    status: todo
    comment: >-
      Nutzerseitige Fehler auf übersetzte Schlüssel und feste Codes umstellen.
  icon-translations:
    status: todo
    comment: >-
      Verbliebene Python-Icons nach icons.json übertragen.
  reconfiguration-flow:
    status: todo
    comment: >-
      Setup-Felder über einen Reconfigure-Schritt am vorhandenen Entry bearbeiten.
  repair-issues:
    status: todo
    comment: >-
      Behebbare Dauerfehler in der HA-Issue-Registry abbilden.
  stale-devices:
    status: todo
    comment: >-
      Entitätsbereinigung existiert. Gerätegranularität und Auswirkung auf die Registry klären.

  # Platinum
  async-dependency:
    status: todo
    comment: >-
      Synchronen TR-064-Zugriff über fritzconnection durch einen Async-Pfad ersetzen.
  inject-websession:
    status: todo
    comment: >-
      HTTP-Adapter teilen die HA-Session. TR-064 nutzt sie bisher nicht.
  strict-typing:
    status: todo
    comment: >-
      Strikten mypy-Check und durchgängige Backend-Typisierung ergänzen.
```

## Umsetzungspakete

S ist ein kleiner, eigenständig prüfbarer PR. M umfasst mehrere eng zusammenhängende Änderungen. L wird in mehrere PRs mit eigenen Tests geteilt. Die Dateinamen nennen die jeweils erwarteten Schwerpunkte.

| Paket | Ziel | Betroffene Dateien | Aufwand und Risiko | Testbedarf | Karte |
| --- | --- | --- | --- | --- | --- |
| B1 · Config-Flow-Tests und Feldtexte | Messbasis schaffen, fehlende UI-Feldtexte und Abbruch-/Wiederholungspfade abdecken. | `tests/ha/test_live_setup_wizard.py`, `tests/ha/test_live_dashboard_setup.py`, neue gezielte Flow-Tests, `strings.json`, `translations/{de,en}.json`. | M · niedrig. Bei Tests rund um Dashboard-Lesezugriffe müssen Fehler und Wiederholung durch den HA-Flow laufen. | Platzierung in Sidebar und Dashboard, Überspringen, fehlende oder volle View, doppelter Entry, Import und Wiederholung. | Nein |
| B2 · Aktionsregistrierung | `weekly_review` in `async_setup_services` registrieren und aus dem geladenen Entry ausführen (`weekly_review.py:120–148`). | `services.py`, `weekly_review.py`, `tests/ha/test_live_weekly_review.py`. | S · mittel. Änderung betrifft Berechtigung und Aufruf bei entladenem Entry. | Admin- und Nicht-Admin-Aufruf, Rückgabe mit `SupportsResponse.ONLY`, vor Setup, nach Unload und nach Reload, ein einziger Zeitplan. | Nein |
| B3 · Bronze-Doku, Branding und Abhängigkeiten | Removal- und Aktionsdoku ergänzen, regelrelevante Paket- und Markenbelege erheben. | `wiki/{Installation-und-Einrichtung,Installation-and-Setup,Dienste-und-Ereignisse,Services-and-Events}.md`, ggf. Links in `README.md` und `README_de.md`, `brand/` nach Referenzprüfung. Ein offizieller Brands-PR kommt erst bei einer Core-Aufnahme hinzu. | M · niedrig im Repo. | DE/EN gegen `services.yaml` und Speicherpfade prüfen, Links sowie HACS/Hassfest-Job auswerten, Asset-Paketierung prüfen. | Nein |
| B4 · Setup-Prüfungen und Abfrageintervalle | Lokale Voraussetzungen prüfen, externe Validierung bei Aktivierung konsistent machen und Polling je Adapter begründen. | `__init__.py`, `config_flow.py`, `phonebook.py`, `telephony.py`, `friend_manager.py`, `messenger/` und zugehörige `tests/ha/test_live_{setup_wizard,phonebook,phone,messengers}.py`, Übersetzungen bei neuen Fehlern. | L · hoch. Optionale Ausfälle können andernfalls den Hub blockieren. Asset- und Dokuprüfungen laufen unabhängig. | Offline-Ersteinrichtung, deaktivierte Module ohne Requests, Host-/Auth-Fehler, Prüftimeouts, Reload und Fehler beim Teilstart, Backoff/Intervall mit kontrollierter Uhr. | Nein |
| B5 · Gemeinsame Entitätsbasis | Hub-Geräteinformation und Namenskonvention über Plattformen vereinheitlichen. | Neu `entity.py`, dazu `sensor.py`, `binary_sensor.py`, `select.py`, `switch.py` und HA-Registry-Tests. | M · mittel. Bezeichner und bestehende Anpassungen hängen an der Registry-Identität. | Registry mit bestehenden IDs/Anpassungen aufbauen. Gerätezuordnung, Feldwerte, dynamische Entitäten und Listener nach Reload prüfen. | Nein |
| B6 · Runtime-Daten und Bronze-Abnahme | Laufzeitdaten des Entries typisieren, Zugriffspfade umstellen, Bronze-Regeln mit Belegen abschließen. | `__init__.py`, `models.py` oder neues `runtime_data.py`, Entitätsplattformen, `services.py`, `config_flow.py`, `diagnostics.py`, `websocket*.py`, `views.py`, die nachstehend benannten Manager/Stores, HA-Tests, `quality_scale.yaml`. | L · hoch. Globale Handler, bestehende Reconnect-Verträge und Options-Reload greifen auf denselben Zustand zu. | Setup/Unload/Reload, laufende Abos, ältere Stores/Entries, Aufrufe ohne geladenen Entry, Admin-Rechte sowie Regression der vorhandenen WS- und HTTP-Payloads. | Nein |
| S1 · Vollständiger Unload | Nach B6 alle Entry-gebundenen Tasks und Subscriptions nachweislich abbauen. | `__init__.py`, `messenger/__init__.py`, betroffene Adapter, `session_manager.py`, `telephony.py`, `scheduled.py`, `transcription.py`, `websocket_xplora.py`, `starred.py`, HA-Lebenszyklustests. | L · hoch. Starten, Stoppen und Reload können sich überschneiden. | Reload während Adapterstart und laufendem Abruf, mehrfache Ent-/Beladung, Fehler während Setup und Unload, Listener-/Task-Zahl und keine verspäteten Events. | Nein |
| S2 · Laufzeitfehler und Verfügbarkeit | HA-Ausnahmen, Availability, Zustandswechsel-Logs und `PARALLEL_UPDATES` vervollständigen. | `services.py`, `doorbell.py`, `weekly_review.py`, Entitätsplattformen, `telephony.py`, `messenger/`, `privacy.py` und zugehörige HA-Tests. | M · mittel. Automationen können auf `off` oder konkrete Rückgabeobjekte reagieren. | Service-Resultate, ungültige Eingaben, Ausfall und Recovery, Logzählung und Redigierung, Parallelität schreibender Entitätsaktionen. | Nein |
| S3 · Reauth je Adapter | Auth-Fehler zu einem Reauth-Flow für den betroffenen Adapter führen und denselben Hub-Entry behalten. | `config_flow.py`, `messenger/{__init__,base,telegram_user,matrix,discord,whatsapp_waha,signal_cli}.py`, `telephony.py`, `strings.json`, `translations/{de,en}.json`, HA-Flow- und Adaptertests. | L · hoch. Sitzungswechsel, Teilfehler und gleichzeitige Reauth-Anfragen dürfen bestehende Sitzungen und andere Adapter nicht beeinträchtigen. | Abgelaufene Sitzung, falsche neue Daten, Retry, Erfolg, Abbruch, Deduplizierung, gleiche Entry-ID, keine unnötigen externen Aufrufe. | Nein |
| S4 · Silber-Abnahme mit Doku und Coverage | Wie in B1 Abdeckung messen, danach Lücken modulweise schließen. Setup- und Optionsdoku aktualisieren. | `tests/ha/`, `.github/workflows/ci.yml`, `wiki/{Einstellungen,Settings,Installation-und-Einrichtung,Installation-and-Setup}.md`, `quality_scale.yaml`. | L · niedrig für Produktivcode, erheblicher Testaufwand. Ein Gesamtdurchschnitt kann schwache Module verdecken. | Je Python-Modul > 95 % Zeilen, Branch-Bericht zusätzlich prüfen. Doku-Felder gegen Menu- und Form-Schemas abgleichen. | Nein |
| G1 · Geräte und Registry | Hub als Service-Gerät vervollständigen, dynamische/veraltete Geräte entscheiden, Kategorien, Device Classes, Defaults und Icons prüfen. | `entity.py` aus B5, `sensor.py`, `binary_sensor.py`, `select.py`, `switch.py`, `icons.json`, `tests/ha/test_live_friend_sensors.py` und Registry-Tests. | M · hoch bei geänderter Gerätezuordnung. Registry und Automationen hängen an stabilen IDs. | Bestehende und neue Entries, Anlegen, Umbenennen, Entfernen, Offline versus gelöscht, Nutzer-Defaults und übersetzte Icons. | Nein |
| G2 · Diagnose, Reparaturen und Reconfigure | Sicheren HA-Diagnoseexport prüfen, übersetzte Fehler und Repairs ergänzen und den lokalen Setup-Schritt pro Entry erneut anbieten. | `diagnostics.py`, `privacy.py`, neu ggf. `repairs.py`, `config_flow.py`, `dashboard_setup.py`, betroffene Aktions-/Adaptermodule, `strings.json`, `translations/{de,en}.json`, Diagnose- und Flow-Tests. | L · hoch. Freitext birgt Datenschutzrisiken. Das Nachkonfigurieren darf keine doppelten Karten erzeugen. | Tatsächlichen Telefonstatus exportieren. Daten- und Log-Redigierung, Rechte, Issue anlegen/aktualisieren/löschen, Reconfigure mit identischem Entry und nur einem Reload. | Nein |
| G3 · Gold-Doku und Abnahme | Datenaktualisierung und Grenzen erklären, Geräte- und Funktionsübersicht abschließen, bestehende Beispiele, Anwendungsfälle und FAQ abgleichen. | `wiki/{Entitäten-und-Speicher,Entities-and-Storage,Messenger-Module,Messenger-Modules,Fehlerbehebung-und-FAQ,Troubleshooting-and-FAQ}.md`, Installationsseiten, ggf. README-Links, `quality_scale.yaml`. | M · niedrig. Veraltete Voraussetzungen können zu Fehlkonfiguration führen. | Doku gegen Entitäten, Aktionen, Adapter und Fehlermeldungen prüfen, DE/EN vergleichen, Beispiele validieren. | Nein |
| P1 · Async-I/O und HA-Websession | Synchronen TR-064-Pfad ersetzen, HA-Session bei HTTP injizieren und Lebensdauer des Clients prüfen. | `phonebook.py`, `telephony.py`, ggf. Bibliotheks-Clientmodul und Abhängigkeitsfreigabe durch den Hauptentwickler, `tests/ha/test_live_phonebook.py`. | L · hoch. FRITZ!-Telefonbuch, Authentifizierung und unterschiedliche Gerätestände sind betroffen. | Synthetische Antworten für vorhandene Geräteprofile, Auth, Timeout, Abbruch, keine blockierende I/O, HA-Session bleibt brauchbar, alte Optionen funktionieren. | Nein |
| P2 · Strikte Typisierung und Platin-Abnahme | Strikten mypy-Check in Stufen einführen, Entry-, Store-, Adapter- und WS-Verträge absichern. | `__init__.py`, Laufzeitdatentyp aus B6, `models.py`, `messenger/base.py`, weitere Python-Module nach Typbefund, neue mypy-Konfiguration, `.github/workflows/ci.yml`, `quality_scale.yaml`. | L · mittel. Typänderungen an Datenverträgen können beim Refactoring Verhalten verändern. | Strikter mypy-Lauf, Typen der Bibliotheken prüfen, HA- und Node-Tests für Datenverträge und bestehende Coverage-Schwellen. | Nein |

**Reihenfolge.** B1 zuerst beginnen. B2, B3 und B5 können mit getrenntem Dateizuschnitt parallel laufen. B4 baut auf B1 auf. B6 kommt zuletzt, nachdem die Änderungen an Setup, Diensten, Entitäten und Stores integriert sind. Danach S1 vor S2/S3, mit S2 vor der Vereinheitlichung der Auth-Fehler in S3. Doku und Coverage von S4 können ab dem Silber-Start in getrennten Test- oder Wiki-Dateien wachsen. G1 bis G3 schließen Gold nach Silber ab. P1 vor dem Abschluss von P2 durchführen, damit die Typprüfung die endgültigen Client-Verträge abdeckt.

**Abnahme je Stufe.** Jede anwendbare Regel der Zielstufe und aller vorherigen Stufen ist mit Code- oder Dokumentationsbeleg erfüllt. Ausnahmebegründungen werden gegen die offizielle Regel geprüft. Eine Person pflegt die YAML-Status je Stufe, nachdem die zugehörigen PRs aufgenommen wurden. Der Hauptentwickler prüft Hassfest und HACS sowie die betroffene Testsuite und entscheidet bei einem Core-Beitrag über den offiziellen Brands-PR.

## Architektur und Sonderfälle

### Laufzeitdaten, Stores und WebSocket

- `async_setup` registriert Dienste, statische Kartendateien, HTTP-Views und WebSocket-Befehle einmal für die Integration (`__init__.py:69–121`). B6 lässt die einmalige Registrierung und Karten-URL dort. Entry-gebundene Manager, Hub, Transcriber, Scheduler und Wochenrückblick gehen in ein typisiertes `ConfigEntry[ChatAssistantRuntimeData]`. Plattformen, OptionsFlow und Diagnose bekommen die Daten über ihren Entry. Globale Handler lösen den geladenen Entry bei Aufruf auf. Für Aktionen gibt es bereits das Vorbild `not_loaded` (`services.py:110–116`). HTTP und WebSocket brauchen definierte Antworten und Tests für Aufrufe während Setup und Unload.
- Direkte Domain-Zugriffe betreffen `sensor.py:51–62`, `binary_sensor.py:38`, `select.py:23`, `switch.py:26`, `diagnostics.py:99`, `config_flow.py:463`, `websocket.py:67–74`, `websocket_messenger.py:59`, `websocket_stt.py:30`, `views.py:244`, `read_aloud.py:243–244`, `session_manager.py:3940`, `transcription.py:408`, `ringtones.py:209–214` und `starred.py:233–239`. B6 prüft außerdem die HTTP-Views, die heute einen Manager im Konstruktor halten (`__init__.py:86–92`), und die Diagnoseauflösung über den separaten Admin-WebSocket.
- `friends.py:222–225`, `direct_chat_store.py:35–40` und `weekly_review.py:114–116` persistieren mit HA `Store`. Store-Schlüssel, Schema und Schreibverhalten bleiben bei der Runtime-Migration erhalten. Bereits geöffnete Abos und der für Reloads langlebige SessionManager brauchen einen expliziten Übergang (`session_manager.py:4219–4244`). B6 testet zunächst das bestehende Reconnect-Verhalten und legt danach fest, ob ein minimaler globaler Transportzustand oder ein gezieltes Wiederanbinden notwendig ist. S1 überprüft anschließend das vollständige Ende aller Entry-gebundenen Arbeiten.
- `single_config_entry` ist Teil des bestehenden Hub-Modells (`manifest.json:36`, `config_flow.py:417–437`). Reauth und Reconfigure ändern denselben Entry. Optionen anderer Module und bereits hinterlegte Registry-IDs bleiben bei der Migration erhalten. Eine spätere Aufteilung in Subentries wäre eine eigene Architekturentscheidung mit Migrations- und Kompatibilitätstests.

### Optionale Dienste und Fehler

- **Vor dem Speichern.** Die lokale Ersteinrichtung kennt nur die Kartenplatzierung. Für Telefon, Telefonbuch, CardDAV, Telegram, WAHA, Matrix, Discord und Signal existieren bereits Prüfpfade. Wiederverwendete Zugangsdaten, das Pairing per QR und absichtlich deaktivierte Module brauchen je einen beabsichtigten Ablauf. Ein Statusabruf sollte in solchen Prüfungen keine Nachricht versenden oder ein Pairing auslösen (`config_flow.py:1033–1053`, `config_flow.py:1720–1762`, `config_flow.py:1811–1834`, `config_flow.py:1881–1896`, `config_flow.py:1939–1966`, `config_flow.py:2007–2033`).
- **Beim Laden.** Nur zwingende Voraussetzungen für den lokalen Entry dürfen den ganzen Entry blockieren. Vorübergehende harte Startfehler ergeben dort `ConfigEntryNotReady`, zwingende ungültige Zugangsdaten `ConfigEntryAuthFailed` und dauerhafte Fehler, bei denen ein Retry keine Abhilfe schafft `ConfigEntryError`. Optionale Adapter weisen ihren eigenen Status aus, während der lokale Hub weiter startet. Bei aktivierten Modulen Statusprüfungen mit begrenzter Wartezeit und Abbruch im Unload verankern. Der aktuelle Hintergrundstart in `messenger/__init__.py:589–614` und der AMI-Start in `telephony.py:310–335` sind die Ansatzpunkte.
- **Im Betrieb.** Bei definitiver Auth-Ablehnung einmal pro betroffenem Adapter Reauth starten, wenn der Adapter Zugangsdaten hat. Ein Timeout oder ein ausgefallenes Add-on bleibt ein Verbindungsfehler. Bei Signal und WAHA zwischen Add-on-Verbindung und entkoppeltem Konto unterscheiden. Reparaturen in G2 passen zu dauerhaft erforderlichen Nutzeraktionen, etwa fehlerhafter Add-on-Konfiguration. Dieselbe Ursache soll beim Retry weder weitere Issues noch weitere Warnungen anlegen. Fehlerdaten laufen durch `privacy.redact_sensitive_text` oder werden vor Ausgabe einem festen Fehlercode zugeordnet (`privacy.py:129`, `telephony.py:184–207`, `messenger/__init__.py:596–603`).

### Entitäten, Diagnose und Karte

- `_attr_has_entity_name` und `_attr_translation_key` erfüllen unterschiedliche Regeln. B5 und G1 sichern beides mitsamt `DeviceInfo`, Registry-ID, Platzhaltern und Select-Werten. Ein negativer Connectivity-Zustand bleibt sinnvoll, wenn der Adapter Auskunft über Nichterreichbarkeit hat. `unavailable` oder `unknown` ist für fehlende Datengrundlage zu prüfen. Bei einem festen Service-Hub sind `dynamic-devices` und `stale-devices` begründbare Ausnahmen. Wenn Freund oder Station als eigene Geräte modelliert werden, müssen sie ohne Reload erscheinen und bei echter Löschung sauber aus der Registry verschwinden (`sensor.py:83–112`, `binary_sensor.py:58–90`, `binary_sensor.py:183–196`, `binary_sensor.py:245–269`, `switch.py:38–66`).
- Für die HA-Diagnose aggregierte Zähler, boolesche Zustände und feste Fehlerklassen bevorzugen. `diagnostics.py:88–92` kürzt bisher redigierten Freitext, und `diagnostics.py:138–163` exportiert redigierte Options. G2 prüft konkrete Exportfelder und getrennt den Admin-WebSocket. Synthetische Tests müssen Nachrichten, Transkripte, Freundes-URLs, Sitzungsdaten und Zugangsdaten im Export ausschließen. Reparaturtexte bekommen übersetzte Schlüssel und neutrale Platzhalter.
- Die große Karte bindet sich über `chatassistant/subscribe_events` an den Backend-Vertrag und ruft getrennte Telefon-, Xplora- und Messenger-Befehle auf (`cards/chatassistant-card.js:1484–1487`, `cards/chatassistant-card.js:5177`, `cards/chatassistant-card.js:5880`, `cards/chatassistant-card.js:7730`). Qualitätsstufen lassen sich am Backend, an Assets und Dokumentation bearbeiten. Die Vertrags- und Reconnect-Tests decken Auswirkungen auf die Karte ab. Falls ein späterer PR doch Kartenquelltext ändern muss, braucht er ein eigenes `karte`-Issue und dessen exklusiven Bearbeitungszeitraum (`AGENTS.md:16–24`).

### Testabdeckung und strikte Typisierung

- Lokale Baseline aus `tests/ha` mit `python -m pytest . -q -p no:cacheprovider --rootdir=. --cov=custom_components.chatassistant --cov-branch --cov-report=term-missing --cov-report=json`. Ergebnis **362 bestanden, 1 übersprungen**. **81,6 % Zeilen** (14.485 von 17.744), **67,9 % Zweige** und **13 von 62 Python-Modulen über 95 % Zeilenabdeckung**. In `config_flow.py` sind es **64,1 % Zeilen**, **49,2 % Zweige**. Offene Beispiele sind fehlende Dashboard-Ansicht und Import (`config_flow.py:368–372`, `config_flow.py:431–437`). Die größten absoluten Lücken liegen in `session_manager.py`, `messenger/telegram_user.py`, `config_flow.py`, `messenger/signal_cli.py` und `messenger/matrix.py`. Gemessen in der lokalen Testinstanz mit HA 2026.10.4 und simulierten Diensten. Die Installationsdoku nennt HA ab 2026.11.0 (`wiki/Installation-und-Einrichtung.md:5–9`). Der optionale Sprachtest benötigt ein Vosk-Modell und PCM-Audio (`tests/ha/test_live_speech.py:29–32`). Die vorhandene HA-CI startet die Suite ohne Coverage-Gate (`.github/workflows/ci.yml:105–108`).
- B1/B4 zielen auf 100 % für den Config Flow und testen den OptionsFlow im gleichen Modul über HA-Einstiegspunkte. S4 setzt **> 95 % Zeilen pro Python-Modul** als Silber-Abnahme. Das Ziel gilt damit auch für Gold und Platin. Zeilen und Zweige werden in der Baseline getrennt ausgewiesen. Node- und UI-Tests prüfen die Frontend-Verträge zusätzlich. [Config-Flow-Abdeckung](https://contributors.home-assistant.io/core/quality-scale/config-flow-test-coverage/) · [Allgemeine Testabdeckung](https://contributors.home-assistant.io/core/quality-scale/test-coverage/)
- P2 beginnt bei `ConfigEntry[ChatAssistantRuntimeData]`, den Store-Daten und geteilten Adapter-/WS-Payloads. Tatsächlich dynamische HA- oder Drittanbieter-Payloads werden am Rand validiert, bevor der Code sie intern typisiert. Abhängigkeiten brauchen nutzbare `py.typed`-Marker oder Stubs. Eine eigene strikte mypy-Konfiguration ist der lokale Gegenpart zur offiziellen Core-Liste `.strict-typing` (`ruff.toml:1–9`, `manifest.json:31–34`). [Regel](https://contributors.home-assistant.io/core/quality-scale/strict-typing/)

## Aufteilung zwischen Agenten

- **Weiterer Agent aus #122** übernimmt die abgestimmten Bronze-Codepakete B1, B2 und B4 bis B6 nacheinander. #122 hat bereits `docs/bronze_plan.md` und `quality_scale.yaml` als Arbeitsgrundlage. Vor der Umsetzung werden die zusätzliche Bewertung der zwei Doku-Regeln, der Polling-Pfade und der fehlenden Flow-Feldtexte sowie die strengere Brands-Prüfung mit diesem Plan abgeglichen. Der für #122 vorgesehene Freigabeschritt bleibt dort maßgeblich. [Issue #122](https://github.com/nukleuz80/ha_chatassistant/issues/122)
- **Codex** übernimmt B3 nach Abgleich der betroffenen Wiki-/README-Abschnitte mit #120. In Silber kann Codex S4 in neuen Testdateien und im Wiki parallel zu S1–S3 vorbereiten. Tests, die bestehende Flow- oder Messenger-Dateien anfassen, gehen an den jeweiligen Paketeigentümer. Nach Silber kann G3 parallel zu G1/G2 laufen. [PR #120](https://github.com/nukleuz80/ha_chatassistant/pull/120)
- **Gemeinsame Dateien** bekommen je eine Zuständigkeit zur selben Zeit. B4/B6 und S1/S3 werden wegen `__init__.py`, `config_flow.py` bzw. `messenger/__init__.py` nicht parallel in denselben Dateien bearbeitet. Bei G1/G2 gilt das ebenso für Sprachdateien und Entitätsverträge. P1/P2 werden am Telefonbuch-Client nacheinander ausgeführt. Änderungen an `quality_scale.yaml` bündelt der Hauptentwickler oder der jeweils zuständige Stufen-PR. Umsetzungspakete laufen als eigene Issues und PRs nach `AGENTS.md:10–20` und `AGENTS.md:63–72`.
