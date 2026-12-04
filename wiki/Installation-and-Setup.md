🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Installation-und-Einrichtung)

All ways to install ChatAssistant and its optional local add-ons.

## Requirements

| Component | Requirement | Notes |
| :--- | :--- | :--- |
| **Home Assistant** | Core `2026.11.0` or newer | Works with Home Assistant Marketplace / HACS |
| **HTTPS / localhost** | Required for microphone & camera | Browsers block WebRTC media access on plain `http://` (without HTTPS, only listen-only `recvonly` works) |
| **ffmpeg** *(optional)* | Built into Home Assistant OS | Needed for voice messages in messenger modules |
| **Alexa Media Player** *(optional)* | For Echo announcements | See [Call Log, Statistics & Push](Call-Log-Statistics-and-Push) |

## 1. Install via Marketplace / HACS (recommended)

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Click the badge above, or open **Marketplace → ⋮ (top right) → Custom repositories** in Home Assistant.
2. Add `https://github.com/nukleuz80/ha_chatassistant` with category **Integration**.
3. Search for **ChatAssistant**, click **Download** (`chatassistant.zip` is fetched automatically), and restart Home Assistant.

## 2. Manual Installation

1. Download `chatassistant.zip` from the [latest release](https://github.com/nukleuz80/ha_chatassistant/releases/latest).
2. Unpack it into `/config/custom_components/chatassistant/`.
3. Restart Home Assistant.

> [!NOTE]
> Home Assistant automatically installs the Python dependencies (`fritzconnection>=1.13.0`, `segno==1.6.6`, `telethon==1.46.0`) on first load.

## 3. Add the Integration

[![Add ChatAssistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

ChatAssistant uses a single config entry (`single_config_entry: true`) that creates the **ChatAssistant Hub** device. All optional modules are configured under **Settings → Devices & services → ChatAssistant → Configure** (see [Settings](Settings)).

## 4. Add the Dashboard Card

Since **v2.8.1**, the integration serves and loads `chatassistant-card.js` automatically at `/chatassistant_card/chatassistant-card.js?v=<version>`. No manual dashboard resource is needed.

### Upgrading from v2.8.0 or older

If you previously configured a manual card resource:
1. Remove the old `/local/chatassistant/chatassistant-card.js` dashboard resource or `extra_module_url` entry.
2. Delete `/config/www/chatassistant/` (legacy snapshots in `history/` are moved automatically to `/config/chatassistant/snapshots/` on startup).

## 5. Install Optional Apps via App Repository

Three optional features use Home Assistant apps bundled directly in this repository:

| App | Folder | Purpose | Guide |
| :--- | :--- | :--- | :--- |
| **Telefon (ChatAssistant)** | `addon/telefon` | FRITZ!Box & SIP landline | [Landline via FRITZ!Box](Landline-via-FRITZBox) |
| **WAHA WhatsApp (ChatAssistant)** | `addon/waha` | WhatsApp module as a linked device | [Messenger Modules](Messenger-Modules#setting-up-whatsapp) |
| **Signal (ChatAssistant)** | `addon/signal` | Signal module (`signal-cli-rest-api`) | [Messenger Modules](Messenger-Modules#setting-up-signal) |

**Install via Add-on Repository (recommended since v2.41.0):**

[![Add Repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)

Or open **Settings → Apps → App store → ⋮ → Repositories**, add `https://github.com/nukleuz80/ha_chatassistant`, and install the desired app directly from the store.

## 6. Optional `configuration.yaml` Allowlist

For sending local visitor snapshots (e.g., via `telegram_bot`) and using `chatassistant.transcribe` on files outside `/media`:

```yaml
homeassistant:
  allowlist_external_dirs:
    - /config/chatassistant
```

## Next Steps

* 🚀 Up and running in 5 minutes: [Quick Start](Quick-Start)
* 🌐 Remote access via Nabu Casa, Cloudflare or Tailscale: [Tailscale Access in 5 Steps](Friends-and-Remote-Connections#tailscale-access-in-5-steps)
* 🎛️ All options explained: [Settings](Settings)
