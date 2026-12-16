# Abhängigkeiten & Upstream-Quellen (`dependency-transparency`)

Alle Laufzeit-Abhängigkeiten der Integration sind in [`custom_components/chatassistant/manifest.json`](../custom_components/chatassistant/manifest.json) deklariert. Optionale lokale Add-ons für Messenger und Festnetz befinden sich im Verzeichnis [`addon/`](../addon/).

## 1. PyPI-Pakete (`manifest.json` -> `requirements`)

| Paket | Version in `manifest.json` | Einsatzzweck | PyPI & Upstream-Quelle |
|---|---|---|---|
| `fritzconnection` | `>=1.13.0` | TR-064-Telefonbuchabruf von der FRITZ!Box (`phonebook.py`) | [PyPI](https://pypi.org/project/fritzconnection/) · [GitHub](https://github.com/kbr/fritzconnection) |
| `segno` | `==1.6.6` | Lokale QR-Code-Generierung ohne externe Dienste | [PyPI](https://pypi.org/project/segno/) · [GitHub](https://github.com/heuer/segno) |
| `telethon` | `==1.46.0` | Optionales Telegram-Nutzerkonto über MTProto (`messenger/telegram_user.py`) | [PyPI](https://pypi.org/project/Telethon/) · [GitHub](https://github.com/LonamiWebs/Telethon) |

Alle drei Pakete werden als signierte/veröffentlichte Releases über PyPI bezogen; die vollständige Liste wird in der GitHub-Actions-CI (`.github/workflows/ci.yml`) installiert und gegen die Testsuite geprüft.

## 2. Home-Assistant-Komponenten

- **`dependencies` (erforderlich):** `frontend`, `http`, `panel_custom`, `websocket_api`
- **`after_dependencies` (optional, Ladereihenfolge):** `assist_pipeline`, `cloud`, `conversation`, `ffmpeg`, `hassio`, `lovelace`, `network`, `recorder`, `stt`, `telegram_bot`, `web_rtc`

## 3. Optionale lokale Add-on- / Gateway-Images (`addon/*/build.yaml`)

| Add-on | Basis-Image (`build.yaml`) | Einsatzzweck | Upstream-Quelle |
|---|---|---|---|
| `addon/waha` | `devlikeapro/waha:gows-2026.11.1` (`gows-arm-2026.11.1` auf `aarch64`) | Optionales lokales WhatsApp-Gateway | [GitHub (devlikeapro/waha)](https://github.com/devlikeapro/waha) |
| `addon/signal` | `bbernhard/signal-cli-rest-api:0.102` | Optionales lokales Signal-REST-Gateway | [GitHub (bbernhard/signal-cli-rest-api)](https://github.com/bbernhard/signal-cli-rest-api) |
| `addon/telefon` | `ghcr.io/home-assistant/amd64-base:3.22` (`aarch64-base:3.22`) | Optionaler lokaler Asterisk-/SIP-Dienst für Festnetz | [GitHub (home-assistant/docker-base)](https://github.com/home-assistant/docker-base) |
