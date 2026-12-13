🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Installation-und-Einrichtung)

All ways to install ChatAssistant and its optional local add-ons.

## Requirements

| Component | Requirement | Notes |
| :--- | :--- | :--- |
| **Home Assistant** | Core `2026.11.0` or newer | Works with Home Assistant Marketplace |
| **HTTPS / localhost** | Required for microphone & camera | Browsers block WebRTC media access on plain `http://` (without HTTPS, only listen-only `recvonly` works) |
| **ffmpeg** *(optional)* | Built into Home Assistant OS | Needed for voice messages in messenger modules |
| **Alexa Media Player** *(optional)* | For Echo announcements | See [Call Log, Statistics & Push](Call-Log-Statistics-and-Push) |

## 1. Install via Marketplace (recommended)

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Click the badge above, or open **Marketplace → ⋮ (top right) → Custom repositories** in Home Assistant.
2. Add `https://github.com/nukleuz80/ha_chatassistant` with category **Integration**.
3. Search for **ChatAssistant**, click **Download** (`chatassistant.zip` is fetched automatically), and restart Home Assistant.

**Updates.** The Marketplace offers stable releases by default. To try a pre-release, use **⋮ → Redownload → Show beta versions**, select the release and restart Home Assistant. Updates include earlier changes. See [the FAQ](Troubleshooting-and-FAQ#why-does-the-marketplace-offer-an-older-version).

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

**Since v2.54.0** the setup asks at the end where the card should appear: an own **ChatAssistant** page in the sidebar, the top of a view of a dashboard (dashboard and view selectable) or nowhere. Later via **Options → 🧩 Show the card**. Only dashboards edited in the UI are offered.

### Upgrading from v2.8.0 or older

If you previously configured a manual card resource:
1. Remove the old `/local/chatassistant/chatassistant-card.js` dashboard resource or `extra_module_url` entry.
2. Restart with the current integration first. It migrates legacy snapshots from `/config/www/chatassistant/history/` to `/config/chatassistant/snapshots/`. Once you have verified the move, you can remove the old directory.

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

### Without an app store: apps via Docker on another machine (since v2.54.1)

The integration reaches the apps by address and port, so they can also run on a NAS, mini PC or server – for **Home Assistant Container/Core** without an app store, or to take load off the HA machine. The folder [`docker/`](https://github.com/nukleuz80/ha_chatassistant/tree/main/docker) contains a ready `docker-compose.yml`:

1. Copy the `docker/` folder to the machine (or clone the repository).
2. **Phone:** copy `telefon/options.example.json` to `telefon/options.json` and fill it in (same fields as the app options, `listen_lan` must be `true`), then `docker compose up -d telefon`. The container uses the host network and needs the free ports `5038` (AMI), `8188` (WebSocket), `5070/udp` (SIP) and `10000–10200/udp` (audio).
3. **Signal:** `docker compose up -d signal`. Port `8080` has no password protection – reachable from your LAN only.
4. **WhatsApp:** copy `.env.example` to `.env`, set `WAHA_API_KEY` (at least 16 characters), then `docker compose up -d waha`. Port `3000`.
5. In the ChatAssistant options enter the **IP of this machine** instead of the prefilled local address or app address: landline (address + secret), Signal URL `http://APP-HOST:8080`, WAHA URL `http://APP-HOST:3000`.

Updates: `docker compose pull && docker compose up -d`; rebuild the phone with `docker compose build --pull telefon`. On ARM machines (Raspberry Pi) set `TELEFON_BASE=ghcr.io/home-assistant/aarch64-base:3.22` for the phone and use the image `devlikeapro/waha:gows-arm` for WAHA.

## 6. Optional `configuration.yaml` Allowlist

For sending local visitor snapshots (e.g., via `telegram_bot`) and using `chatassistant.transcribe` on files outside `/media`:

```yaml
homeassistant:
  allowlist_external_dirs:
    - /config/chatassistant
```

## 7. Removing ChatAssistant

To completely remove ChatAssistant from Home Assistant:

1. **Delete the integration:** Go to **Settings → Devices & services → ChatAssistant → ⋮ → Delete** and confirm. This removes the config entry, all entities, and the optional sidebar panel.
2. **Remove integration files:**
   - **Installed via Marketplace (HACS):** Open the Marketplace, choose **ChatAssistant → ⋮ → Remove**.
   - **Manual installation:** Delete the `/config/custom_components/chatassistant/` directory.
3. **Remove optional apps / containers (if used):** Uninstall the optional apps (*Telefon*, *WAHA WhatsApp*, *Signal*) under **Settings → Apps**, or stop and remove their Docker containers.
4. **Restart Home Assistant.**
5. **Clean up stored data (optional):** Local data (settings, call logs, friends, starred messages, transcripts, and ringtones in `/config/.storage/chatassistant*`, as well as snapshots/media in `/config/chatassistant/`) is preserved when deleting the integration and can be removed manually if no longer needed. If you added `/config/chatassistant` to `allowlist_external_dirs` in `configuration.yaml`, remove that line as well.

## Next Steps

* 🚀 Up and running in 5 minutes: [Quick Start](Quick-Start)
* 🌐 Remote access via Nabu Casa, Cloudflare or Tailscale: [Tailscale Access in 5 Steps](Friends-and-Remote-Connections#tailscale-access-in-5-steps)
* 🎛️ All options explained: [Settings](Settings)
