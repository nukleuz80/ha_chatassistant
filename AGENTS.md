# AGENTS.md – Regeln für KI-Agenten in diesem Repository

ChatAssistant wird von zwei KI-Agenten entwickelt:

- **Hauptentwickler** (Claude): plant, baut die Karte, prüft, merged und veröffentlicht.
- **Zweit-Agenten** (Codex und andere): bauen Pakete aus Issues, testen, reviewen und
  recherchieren. Für sie gelten alle Regeln unten verbindlich.

Im Zweifel: nichts ändern, im Issue nachfragen.

## 1. Arbeitsweise für Zweit-Agenten

- **Nur im eigenen Klon** `~/codex/ha_chatassistant` arbeiten, nie im Arbeitsordner des
  Hauptentwicklers oder in einer laufenden Home-Assistant-Installation.
- **Ein Zweig je Thema:** `codex/<thema>` (z. B. `codex/read-aloud-test`), abgezweigt vom
  Basiszweig, den das Issue nennt (`Basis: beta` oder `Basis: main`). Nennt es keinen:
  neue Funktionen von `beta`, Fehlerbehebungen von `main`.
- **Abgabe nur als Pull Request** gegen denselben Basiszweig (`gh pr create --base …`).
  Nie direkt auf `main` oder `beta` pushen, nie selbst mergen.
- **Nur Issues mit dem Label `codex`** bearbeiten. Ein PR je Issue. Nur die Dateien ändern,
  die das Issue nennt; braucht es weitere, im Issue nachfragen.
- **Nicht anfassen:** Version (`manifest.json`, `CA_VERSION`, README-Badges), Git-Tags,
  GitHub-Releases, `CHANGELOG*.md`, `BACKLOG*.md`. Das pflegt der Hauptentwickler beim Release.
- **Die Karte** `custom_components/chatassistant/cards/chatassistant-card.js` nur bei Issues
  mit dem Label `karte`. Davon ist höchstens eines gleichzeitig offen; solange es läuft,
  ändert der Hauptentwickler die Karte nicht.
- **Issues mit „nur Befunde“** (Review, Log-Durchsicht, Recherche): kein Code ändern, kein PR,
  sofern das Issue nichts anderes sagt; Ergebnis so abliefern, wie das Issue es verlangt.

## 2. Home Assistant: nur lesen

- Home Assistant und alle angebundenen Systeme **nur lesend** nutzen (Zustände, Logs,
  Konfiguration ansehen).
- **Verboten:** Deploy, Neustart, Dienstaufrufe, Änderungen an Dashboards, Automationen,
  Skripten, Helfern, Integrationen, Brainstorm-Einträgen oder an irgendeiner Datei der
  HA-Konfiguration (auch nicht unter `/mnt/ha_config`).
- Keine Zugangsdaten, Adressen, IPs, Hostnamen, Token, Personennamen oder Entitäts-IDs aus
  einer echten Installation in Code, Tests, Commits, Issues oder PRs schreiben. Das
  Repository ist öffentlich.

## 3. Datenschutz ab Werk

- Jede Funktion, die Daten aus dem Haus gibt (Cloud-KI, externe Dienste, Freunde, Push mit
  Inhalt), ist **ab Werk aus** und wird bewusst eingeschaltet.
- Keine Inhalte (Nachrichten, Transkripte, URLs von Freunden, Nabu-Casa-Adressen) in Logs,
  Ereignissen auf dem Bus oder Diagnosedaten. Fehlertexte über `privacy.redact_sensitive_text`.

## 4. Code-Standards (Home Assistant)

Es gelten die offiziellen Richtlinien von
[developers.home-assistant.io](https://developers.home-assistant.io/). Kurzfassung:

- **Python:** jede Datei beginnt mit `from __future__ import annotations`; moderne Typen
  (`dict[str, Any]`, `list[str]`, `Callable[[], None]`); PEP 8, `ruff` (Konfiguration in
  `ruff.toml`), 88 Zeichen, doppelte Anführungszeichen, Importe: stdlib → Drittanbieter →
  `homeassistant` → relativ.
- **Kein Blockieren im Event-Loop:** Datei-I/O und schwere Arbeit über
  `await hass.async_add_executor_job(...)` oder asyncio.
- **Logging:** `_LOGGER = logging.getLogger(__name__)`; keine nackten `except:`, Fehler nicht
  stumm verschlucken; Ausnahmen aus `homeassistant.exceptions` (`HomeAssistantError`,
  `ServiceValidationError`, `ConfigEntryNotReady`).
- **Entitäten:** `_attr_has_entity_name = True`, stabile `_attr_unique_id`, `DeviceInfo`,
  `_attr_translation_key`.
- **Zustand** über `homeassistant.helpers.storage.Store`; zur Laufzeit nie Dateien unter
  `custom_components/` ändern.
- **Lebenszyklus:** alles, was `async_setup_entry` registriert, wird in `async_unload_entry`
  wieder abgebaut; Reload nur über `hass.config_entries.async_reload`; keine Reload-Schleifen,
  keine doppelten Listener, keine Ereignisfluten.
- **Texte:** neue Nutzertexte im Backend in `strings.json` und `translations/de.json` +
  `translations/en.json`, nie fest im Code. In der Karte über `caT('…')` mit englischer
  Übersetzung in der Sprachtabelle.
- **Karte:** Theme-Variablen (`var(--primary-color)` usw.) für Hell/Dunkel, mobil nutzbar
  (Touch-Ziele ≥ 44 px), Barrierefreiheit (`aria-label`, Tastatur).
- **Integration Quality Scale:** Alle Stufen sind Pflicht, Bronze, Silber, Gold und Platin
  ([Regeln](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules)).
  Alle Regeln sind seit `v1.1.0-rc.4` erfüllt oder begründet nicht anwendbar, und keine
  Änderung darf dahinter zurückfallen. Beim Programmieren von Anfang an beachten:
  - **Platin, asynchron:** Netzwerk- und Gerätezugriffe nur asynchron. Keine neue Bibliothek,
    die blockierend auf das Netz zugreift, auch nicht im Executor. Der Executor ist für
    Dateien und Rechenarbeit da.
  - **Platin, HTTP-Sitzung:** `async_get_clientsession` oder, mit Begründung,
    `async_create_clientsession` verwenden, nie eine eigene `ClientSession`. Eine neue
    Bibliothek mit HTTP muss diese Sitzung annehmen.
  - **Platin, Typen:** `mypy --strict` ohne Befund. Kein neues `Any`, `cast` oder
    `# type: ignore`, um einen Befund zu umgehen; ist es unvermeidbar, den Grund dazuschreiben.
  - **Gold, Silber, Bronze:** neue Entität mit `EntityCategory`, `device_class`, Übersetzung und
    Symbol; Seltenes ab Werk aus. Neue Ausnahme mit `translation_key`. Einrichtungsfehler als
    Reparaturhinweis. Diagnose ohne private Daten. Ausfall und Rückkehr je einmal ins Log.
  - **Doku und Tests:** neue Funktion oder Option auf Deutsch und Englisch dokumentieren,
    Abdeckung ≥ 95 %, Fehlerfälle mittesten.
  - **Nachweis:** Berührt eine Änderung eine Regel, `quality_scale.yaml` mit Beleg (`comment:`)
    nachziehen und im PR nennen. Lässt sich eine Regel nicht einhalten, vor dem Bauen
    nachfragen. Nie still auf `todo` oder `exempt` setzen.

## 5. Tests

Backend-Tests laufen in einer echten Home-Assistant-Testinstanz (~3 min):

```
cd tests/ha && ~/ca-test-venv/bin/python -m pytest . -q -p no:cacheprovider --rootdir=.
```

Kartentests: `node --test tests/*.js`. Zu jeder Änderung einen Test ergänzen, wenn sie sich
prüfen lässt. `ruff check` nur auf die geänderten Python-Dateien (der Bestand hat Altbefunde).

## 6. Pull Request

Jeder PR beschreibt:

1. **Was** geändert wurde (Dateien, Verhalten).
2. **Warum** (Issue-Nummer, `Closes #<nr>`).
3. **Testergebnis mit Zahlen** (z. B. „157 passed, 1 skipped“; Node-Tests „23 pass“).
4. **Was ungeprüft ist** (z. B. „nicht auf echtem Gerät getestet“).

## 7. Release-Züge

Stabile Versionen erscheinen alle zwei Wochen montags. Ab dem Freitag davor (drei Ruhetage)
werden nur noch Fehlerbehebungen gemerged, auch PRs von Zweit-Agenten. Ein PR mit „Merge
erst nach …“ im Issue wartet bis zu diesem Datum.

## 8. Zweige `main` und `beta`

- **`main`** ist der stabile Stand: nur Fehlerbehebungen, Doku und Sicherheitsfixes.
  Von hier kommen die stabilen Versionen `X.Y.Z` der Release-Züge.
- **`beta`** sammelt neue Funktionen. Versionen von dort heißen `X.Y.0-beta.N` und
  erscheinen immer als Pre-release.
- Der Hauptentwickler führt `main` regelmäßig in `beta` zusammen und zum Release-Zug
  `beta` in `main`. Zweit-Agenten mergen keine Zweige ineinander.
