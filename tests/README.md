# ChatAssistant Tests

## Release- & ZIP-Prüfung lokal ausführen

Die automatisierten Unit-Tests (mit synthetischen Beispieldateien für stabile Tags, Betas, Versionsabweichungen und veraltete ZIP-Archive) laufen ohne Home-Assistant-Abhängigkeiten:

```bash
python -m unittest tests/test_release_verification.py -v
```

Um ein konkretes `chatassistant.zip` lokal gegen einen Tag oder den aktuellen Arbeitsstand zu prüfen:

```bash
python scripts/verify_release.py --tag v2.65.12 --zip chatassistant.zip --repo . --ref v2.65.12
```
