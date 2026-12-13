# ChatAssistant – Bronze Quality Scale Plan (#122)

Ziel dieses Plans ist die schrittweise Erfüllung der Stufe **Bronze** der Home-Assistant-[Integration Quality Scale](https://www.home-assistant.io/docs/quality_scale/) in kleinen, einzeln testbaren Pull Requests (`<= ~400` geänderte Zeilen pro PR), ohne Änderung an Nutzer-Funktionen, Optionen, Entity-IDs oder `cards/*.js`.

> Hinweis zu `#125`: Dieser Plan ist mit dem Gesamtplan `docs/PLAN_quality_scale.md` (`#125`) auf alle **20** Bronze-Regeln abgeglichen. Freigegebene PR-Reihenfolge (`#123`): **PR 1 → PR 3 → PR 2 → PR 4 → PR 6 (a/b) → PR 5**.

---

## 1. Ist-Stand aller 20 Bronze-Regeln

| Regel | Status | Ist-Stand (Beleg `Datei:Zeile`) | Was fehlt | Geplante Änderung | Risiko | PR-Paket |
|---|---|---|---|---|---|---|
| `action-setup` | `todo` | `services.py:129` (`async_setup_services` in `__init__.py:118` -> `async_setup`), aber `weekly_review.py:123` registriert `weekly_review` erst in `WeeklyReview.async_start()` innerhalb `async_setup_entry` (`__init__.py:201-202`). | `chatassistant.weekly_review` muss einmalig in `async_setup` registriert werden und bei fehlendem Entry `ServiceValidationError("not_loaded")` werfen. | `weekly_review`-Dienstregistrierung nach `async_setup` / `services.py` verlagern, Handler delegiert an geladenen `WeeklyReview` oder wirft `ServiceValidationError`. | niedrig | **PR 2** (`agent2/bronze-action-setup`) |
| `appropriate-polling` | `todo` | `manifest.json:25` (`iot_class: local_push`); `friend_manager.py:42-50` fragt Erreichbarkeit alle 5 Min ab, `messenger/matrix.py` nutzt Long Polling, `messenger/signal_cli.py` regelmäßige Kontoprüfung. | Intervalle, Timeouts und Backoff je aktiv abfragendem Adapter begründen und testen. | Polling-/Retry-Grenzen dokumentieren und mit Transport-/Clock-Tests absichern. | niedrig | **PR 4** (`agent2/bronze-setup-checks`) |
| `brands` | `todo` | `custom_components/chatassistant/brand/` enthält `icon.png`, `icon@2x.png`, `logo.png`, `logo@2x.png`, zusätzlich aber `icon.svg` und `logo.svg` (Hassfest-Warnung `BRAND_IMAGES`). | Nicht erlaubte SVG-Dateien im `brand/`-Ordner entfernen (oder prüfen, ob sie anderweitig referenziert werden). | `brand/icon.svg` und `brand/logo.svg` nach Referenzprüfung entfernen; Hassfest-Warnung verschwindet. | niedrig | **PR 3** (`agent2/bronze-brands`) |
| `common-modules` | `todo` | Klare Modultrennung (`const.py`, `models.py`, `session_manager.py`, `messenger/`, `services.py`, `views.py`, `websocket*.py`), aber Hub-Geräteidentität/-Namensbasis wiederholt sich in `sensor.py`, `binary_sensor.py`, `select.py`, `switch.py`. | Gemeinsame Entity-/Device-Basisklasse in `entity.py` bündeln. | Gemeinsame `ChatAssistantEntity`-Basis in `entity.py` extrahieren und Plattformen darauf umstellen. | niedrig | **PR 6** (`agent2/bronze-runtime-data`) |
| `config-flow-test-coverage` | `done` | `tests/ha/test_config_flow_coverage.py` plus 19 bestehende Flows in `tests/ha/` prüfen `ConfigFlow` und alle 19 `OptionsFlow`-Schritte. | Nichts (in PR 1 erledigt). | Abgeschlossen in PR 1. | niedrig | **PR 1** (`agent2/bronze-config-flow-tests`) |
| `config-flow` | `done` | `ChatAssistantConfigFlow` (`config_flow.py:391`), `ChatAssistantOptionsFlow` (`config_flow.py:440`), `strings.json` + `translations/de.json`, `translations/en.json` inkl. `data_description` für `card`/`card_view`. | Nichts (`data_description` für `place`/`view` in PR 1 ergänzt). | Abgeschlossen in PR 1. | niedrig | **PR 1** (`agent2/bronze-config-flow-tests`) |
| `dependency-transparency` | `todo` | `manifest.json:17-31` deklariert `dependencies`, `after_dependencies` und `requirements` (`fritzconnection`, `segno`, `telethon`). | Upstream-Build-/Release-Prozesse und optionale Container-Images dokumentieren. | Upstream-Quellen/Releases und optionale Gateway-Images kurz dokumentieren. | niedrig | **PR 3** (`agent2/bronze-brands`) |
| `docs-actions` | `todo` | `README.md:331-353` und `README_de.md` dokumentieren die Hauptdienste (`chatassistant.*`), `weekly_review` und `doorbell_test` fehlen noch. | Fehlende Aktionen in der Referenz ergänzen. | `weekly_review` und `doorbell_test` in DE/EN-Doku ergänzen (nach `#120`). | niedrig | **PR 5** (`agent2/bronze-docs-removal`) |
| `docs-conditions` | `exempt` | Integration stellt keine eigenen Home-Assistant-Condition-Typen bereit. | Nichts (Ausnahme in `quality_scale.yaml`). | Bereits als `exempt` begründet. | niedrig | **PR 1** (`agent2/bronze-config-flow-tests`) |
| `docs-high-level-description` | `done` | `README.md:24-49` und `README_de.md` erklären Zweck, Zielgruppe und Architektur verständlich. | Nichts. | Keine Änderung nötig. | niedrig | – |
| `docs-installation-instructions` | `done` | `README.md:68-90` und `README_de.md` dokumentieren HACS/Marketplace und manuelle Installation. | Nichts. | Keine Änderung nötig. | niedrig | – |
| `docs-removal-instructions` | `todo` | `README.md` und `README_de.md` haben noch keinen eigenen Abschnitt zur vollständigen Deinstallation. | Anleitung zum Entfernen der Integration, optionaler Add-ons und der lokalen Daten unter `.storage` / `/config/chatassistant`. | Abschnitt „Entfernen / Removal“ in `README_de.md` und `README.md` ergänzen (abgestimmt mit Codex `#120`). | niedrig | **PR 5** (`agent2/bronze-docs-removal`) |
| `docs-triggers` | `exempt` | Integration stellt keine eigenen HA-Trigger-Plattformen bereit; Bus-Ereignisse nutzen den generischen HA-Ereignisauslöser. | Nichts (Ausnahme in `quality_scale.yaml`). | Bereits als `exempt` begründet. | niedrig | **PR 1** (`agent2/bronze-config-flow-tests`) |
| `entity-event-setup` | `done` | `sensor.py:106,181,250`, `binary_sensor.py:136,221,274`, `select.py:60`, `switch.py:122` registrieren Listener in `async_added_to_hass` per `self.async_on_remove(...)`. | Nichts. | Keine Änderung nötig. | niedrig | – |
| `entity-unique-id` | `done` | `sensor.py:130,156,176,232`, `binary_sensor.py:104,173,242`, `select.py:39`, `switch.py:89` setzen deterministische `_attr_unique_id` mit `entry_id`. | Nichts. | Keine Änderung nötig. | niedrig | – |
| `has-entity-name` | `done` | `sensor.py:86`, `binary_sensor.py:96,163,234`, `select.py:30`, `switch.py:78` setzen `_attr_has_entity_name = True` mit `_attr_translation_key`. | Nichts. | Keine Änderung nötig. | niedrig | – |
| `runtime-data` | `todo` | `__init__.py:74` legt `hass.data[DOMAIN]` an; 17 Dateien greifen auf `hass.data[DOMAIN]` zu (Details in Abschnitt 3). | Umstellung auf typisiertes `ChatAssistantConfigEntry = ConfigEntry[ChatAssistantRuntimeData]` und `entry.runtime_data`. | Schrittweise Umstellung aller 17 Zugriffsstellen (zuletzt und separat, ohne Verhaltensänderung). | mittel | **PR 6** (`agent2/bronze-runtime-data`) |
| `test-before-configure` | `todo` | `async_step_user` (`config_flow.py:417`) ist rein lokal; optionale Schritte (`phone`, `carddav`, `remote`) prüfen Eingaben teils nur syntaktisch. | Einheitliche Verbindungstests im Flow für externe Endpunkte (soweit ohne laufendes Gerät möglich, z. B. CardDAV/Telefon-Reachability-Check mit sauberem Fehlerkey). | Gezielte Flow-Validierungen prüfen und bei Bedarf ergänzen, ohne bestehende Offline-Einrichtung zu blockieren. | mittel | **PR 4** (`agent2/bronze-setup-checks`) |
| `test-before-setup` | `todo` | `async_setup_entry` (`__init__.py:124`) startet lokale Manager und danach `messenger_hub.async_start` / `telephony`; Fehler werden meist geloggt statt `ConfigEntryNotReady` bei kritischen Startfehlern. | Klären, welche Startfehler (z. B. Storage-Ladefehler vs. optionale Messenger-Adapter) zu `ConfigEntryNotReady` führen sollen. | Klares Setup-Fehlerhandling dokumentieren/ergänzen, ohne optionale Module (wie deaktivierte Messenger) am Start zu hindern. | mittel | **PR 4** (`agent2/bronze-setup-checks`) |
| `unique-config-entry` | `done` | `manifest.json:32` (`single_config_entry: true`) und `config_flow.py:421-422,435-436` (`async_set_unique_id(DOMAIN)` + `_abort_if_unique_id_configured()`). | Nichts. | Keine Änderung nötig. | niedrig | – |

---

## 2. Aufteilung in kleine PRs (je `<= ~400` geänderte Zeilen)

Reihenfolge nach Risiko und Abhängigkeiten (Umsetzung erst nach Freigabe dieses Plans):

1. **PR 1 – `agent2/bronze-config-flow-tests` (`config-flow-test-coverage`)**
   - Ziel: 100 % Testabdeckung für `config_flow.py` (`ConfigFlow` + `OptionsFlow`, Abbruch bei zweitem Eintrag, alle Fehlerfälle).
   - Dateien: `tests/ha/test_config_flow_coverage.py` (neu).
   - Umfang: ~250–350 Zeilen.
2. **PR 2 – `agent2/bronze-action-setup` (`action-setup`)**
   - Ziel: `chatassistant.weekly_review` ebenfalls in `async_setup` registrieren und bei fehlendem geladenen Entry `ServiceValidationError("not_loaded")` werfen.
   - Dateien: `custom_components/chatassistant/services.py`, `custom_components/chatassistant/weekly_review.py`, `tests/ha/test_live_weekly_review.py`.
   - Umfang: ~60–100 Zeilen.
3. **PR 3 – `agent2/bronze-brands` (`brands`)**
   - Ziel: Hassfest-Warnung `BRAND_IMAGES` beheben (`icon.svg` / `logo.svg` entfernen, sofern nicht anderweitig referenziert).
   - Dateien: `custom_components/chatassistant/brand/icon.svg`, `custom_components/chatassistant/brand/logo.svg`.
   - Umfang: 2 gelöschte Dateien.
4. **PR 4 – `agent2/bronze-setup-checks` (`test-before-configure`, `test-before-setup`)**
   - Ziel: Saubere Vorabprüfungen im Flow (für konfigurierbare externe Dienste) und klares `ConfigEntryNotReady`-Verhalten in `async_setup_entry`, mit Tests.
   - Dateien: `custom_components/chatassistant/config_flow.py`, `custom_components/chatassistant/__init__.py`, `tests/ha/test_config_flow_coverage.py`.
   - Umfang: ~120–200 Zeilen.
5. **PR 5 – `agent2/bronze-docs-removal` (`docs-removal-instructions`)**
   - Ziel: Abschnitt zum vollständigen Entfernen in `README_de.md` und `README.md` ergänzen (erst nach Abgleich mit Codex-PR `#120`, um Merge-Konflikte zu vermeiden).
   - Dateien: `README.md`, `README_de.md`.
   - Umfang: ~40–60 Zeilen.
6. **PR 6 – `agent2/bronze-runtime-data` (`runtime-data`) – zuletzt und separat**
   - Ziel: Umstieg von `hass.data[DOMAIN]` auf `entry.runtime_data` mit `ChatAssistantConfigEntry = ConfigEntry[ChatAssistantRuntimeData]`. Kein Verhaltens- oder Umbenennungs-Change.
   - Umfang: ~150–250 Zeilen über die unten kartierten Dateien (oder bei Bedarf in 2 Teil-PRs à <= 250 Zeilen).

---

## 3. Exakte Migrationskarte für `runtime-data` (`hass.data[DOMAIN]` → `entry.runtime_data`)

Aktueller Zustand in `__init__.py:74` (und `async_setup_entry` / `async_unload_entry`):

| Datei | Aktueller Zugriff | Ziel nach Umstellung |
|---|---|---|
| `__init__.py:74` | `hass.data[DOMAIN] = {...}` in `async_setup` / `async_setup_entry` | `entry.runtime_data = ChatAssistantRuntimeData(...)`; einmalige `async_setup`-Pfade (`card_url`, `setup_done`) bleiben in `hass.data[DOMAIN]` oder werden sauber getrennt, da `async_setup` vor jedem `ConfigEntry` läuft. |
| `sensor.py:51` | `hass.data[DOMAIN]["session_manager"]` | `entry.runtime_data.session_manager` |
| `binary_sensor.py:38` | `hass.data[DOMAIN]["session_manager"]` | `entry.runtime_data.session_manager` |
| `select.py:23` | `hass.data[DOMAIN]["session_manager"]` | `entry.runtime_data.session_manager` |
| `switch.py:26` | `hass.data[DOMAIN]["session_manager"]` | `entry.runtime_data.session_manager` |
| `diagnostics.py:99` | `hass.data.get(DOMAIN, {})` | `entry.runtime_data` (direkt aus `config_entry`) |
| `config_flow.py:463` | `self.hass.data.get(DOMAIN, {}).get("session_manager")` | `self.config_entry.runtime_data.session_manager` (wenn Entry geladen) |
| `services.py:116` | `hass.data[DOMAIN]["session_manager"]` | `entry.runtime_data.session_manager` über geladenen `ConfigEntry` (`async_loaded_entries(DOMAIN)[0].runtime_data`) |
| `websocket.py:69` | `hass.data[DOMAIN]["session_manager"]` | Hilfsfunktion `_runtime_data(hass)` über aktiven `ConfigEntry` |
| `websocket_messenger.py:59` | `hass.data[DOMAIN]["messenger_hub"]` | `entry.runtime_data.messenger_hub` über aktiven `ConfigEntry` |
| `websocket_stt.py:30` | `hass.data[DOMAIN]["transcriber"]` | `entry.runtime_data.transcriber` über aktiven `ConfigEntry` |
| `read_aloud.py:243` | `hass.data[DOMAIN]["session_manager"]` | `entry.runtime_data.session_manager` über aktiven `ConfigEntry` |
| `ringtones.py:211` | `hass.data[DOMAIN]` | `entry.runtime_data` bzw. explizit übergebenes `ConfigEntry`/Pfad |
| `session_manager.py:3940` | `self.hass.data.get(DOMAIN, {}).get("messenger_hub")` | Referenz auf `messenger_hub` oder `runtime_data` |
| `transcription.py:408` | `self.hass.data[DOMAIN]["messenger_hub"]` | Referenz auf `messenger_hub` über `runtime_data` |
| `views.py:244` | `hass.data[DOMAIN]["messenger_hub"]` | `entry.runtime_data.messenger_hub` über aktiven `ConfigEntry` |
| `starred.py:232` | `hass.data.setdefault(DOMAIN, {})` | Entweder in `ChatAssistantRuntimeData.starred_store` (und in Tests fallback/Helper) |

> Hinweis: `card_url` und `services`/`views`-Einmalregistrierung aus `async_setup(hass, config)` existieren bereits vor dem Laden eines `ConfigEntry` und bleiben sauber getrennt von `entry.runtime_data`.
