# Abhängigkeiten & Upstream-Quellen (`dependency-transparency`)

Die Python- und Home-Assistant-Abhängigkeiten der Integration sind in [`custom_components/chatassistant/manifest.json`](../custom_components/chatassistant/manifest.json) deklariert. Optionale lokale Add-ons für Messenger und Festnetz befinden sich im Verzeichnis [`addon/`](../addon/).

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

## 4. Lokale Weinerkennung im Babyphone

[MediaPipe Tasks Audio 0.10.14](https://www.npmjs.com/package/@mediapipe/tasks-audio/v/0.10.14) und [YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) (TFLite, float32, Modellversion 1) liegen mit der portablen WebAssembly-Laufzeit in [cards/babyphone](../custom_components/chatassistant/cards/babyphone/). Die Kamerastation lädt sie erst beim Einschalten von der eigenen Home-Assistant-Instanz. Die [NOTICE](../custom_components/chatassistant/cards/babyphone/NOTICE) enthält die Quellen und SHA-256-Prüfsummen der unveränderten Dateien. Für beide gilt die [Apache-Lizenz 2.0](../custom_components/chatassistant/cards/babyphone/LICENSE).

## 5. Gesichtseffekte im Videoanruf

[MediaPipe Tasks Vision 1.3.0](https://www.npmjs.com/package/@mediapipe/tasks-vision/v/1.3.0) und das Modell Face Landmarker (float16, Modellversion 1) liegen in [cards/mediapipe](../custom_components/chatassistant/cards/mediapipe/). In `vision_bundle.mjs` ist das Senden von Nutzungsdaten an Google ausgebaut, alle anderen Dateien sind unverändert. Die [NOTICE](../custom_components/chatassistant/cards/mediapipe/NOTICE) enthält Quellen und SHA-256-Prüfsummen. Es gilt die [Apache-Lizenz 2.0](../custom_components/chatassistant/cards/mediapipe/LICENSE).
