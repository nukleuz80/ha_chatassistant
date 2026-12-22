# Security policy

If a bug could expose data or allow unauthorized access, [report it privately on GitHub](https://github.com/nukleuz80/ha_chatassistant/security/advisories/new). **Please keep vulnerabilities out of public issues.** Include the affected version, steps to reproduce using dummy data and the possible impact. Leave out credentials and private logs.

I support the **latest release**. I’ll acknowledge your report within **7 days**. With your permission, I’ll thank you in the changelog (“Thanks to …”). Let me know how you’d like to be credited.

## Review with us

I built ChatAssistant for my own home and use AI to help me develop it. I’d love you to review the code and check whether it matches the documented [data flows](docs/DATA_FLOWS.md). I welcome automated AI scans too. Before reporting a finding, please take a moment to check that the affected code path is actually reachable.

I handle reports about the ChatAssistant integration, the dashboard card and the apps in [`addon/`](addon/). For issues in Home Assistant itself or third-party services, please contact their maintainers directly. For ordinary ChatAssistant bugs, ideas and questions, [open a public issue](https://github.com/nukleuz80/ha_chatassistant/issues/new/choose).

[CI](.github/workflows/ci.yml) runs strict mypy across the integration, Ruff on changed Python files, Hassfest, HACS validation, Node tests and Home Assistant tests. CodeQL, Bandit and pip-audit check every push. What ChatAssistant protects against, and what it does not, is described in the [threat model](docs/THREAT_MODEL.md).

## Sicherheit melden

Wenn ein Fehler Daten offenlegen oder unbefugten Zugriff ermöglichen könnte, [melde ihn bitte vertraulich über GitHub](https://github.com/nukleuz80/ha_chatassistant/security/advisories/new). **Bitte veröffentliche Sicherheitslücken niemals in einem Issue.** Nenne die betroffene Version, beschreibe die möglichen Folgen und zeige mit Beispieldaten, wie sich der Fehler nachstellen lässt. Lass Zugangsdaten und private Protokolle weg.

Ich unterstütze das **neueste Release** und bestätige den Eingang deiner Meldung innerhalb von **7 Tagen**. Mit deiner Erlaubnis danke ich dir im Changelog („Danke an …“). Sag mir gern, wie ich dich nennen darf.

### Prüfe ChatAssistant mit mir

Ich habe ChatAssistant für mein eigenes Zuhause gebaut und entwickle es mit KI-Unterstützung. Ich freue mich, wenn du den Code prüfst und mit den beschriebenen [Datenflüssen](docs/DATENFLUSS.md) vergleichst. Automatisierte KI-Scans sind willkommen – bitte prüfe vor dem Melden kurz, ob der Fund im Code wirklich erreichbar ist.

Ich kümmere mich um Meldungen zur ChatAssistant-Integration, zur Dashboard-Karte und zu den Apps unter [`addon/`](addon/). Bei Problemen in Home Assistant selbst oder in fremden Diensten wende dich bitte direkt an die jeweiligen Entwickler. Für gewöhnliche Fehler in ChatAssistant, Ideen und Fragen [eröffne gern ein öffentliches Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new/choose).

Die [CI](.github/workflows/ci.yml) prüft die gesamte Integration mit mypy im strikten Modus und geänderte Python-Dateien mit Ruff. Dazu kommen Hassfest, die HACS-Validierung sowie Node- und Home-Assistant-Tests. CodeQL, Bandit und pip-audit prüfen jeden Push. Wovor ChatAssistant schützt und wovor nicht, steht im [Bedrohungsmodell](docs/BEDROHUNGSMODELL.md).
