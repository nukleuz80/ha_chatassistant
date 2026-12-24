🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Installation-und-Einrichtung)

All ways to install ChatAssistant and its optional local add-ons.

## Requirements

| Component | Requirement | Notes |
| :--- | :--- | :--- |
| **Home Assistant** | Core `2026.11.0` or newer | Manual installation does not require the Marketplace. |
| **HTTPS / localhost** | Required for microphone and camera | Over plain HTTP on your LAN, you can only listen and watch during a call. |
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

Use the button or go to **Settings → Devices & services → Add integration → ChatAssistant**. Confirm the first dialogs with **OK** and **Submit** without entering anything. Then choose where to place the card. You can skip the name and area at the end.

ChatAssistant creates a single integration entry and the **ChatAssistant Hub** device. Set up optional modules afterwards under **Settings → Devices & services → ChatAssistant → Configure** (gear icon, see [Settings](Settings)).

## 4. Add the Dashboard Card

The integration serves and loads `chatassistant-card.js` automatically at `/chatassistant_card/chatassistant-card.js?v=<version>`. No manual dashboard resource is needed.

In **Show the ChatAssistant card**, choose one of the following under **Place**.

- **🧭 Own page "ChatAssistant" in the sidebar** is selected by default.
- **📋 Dashboard** – Select a dashboard by name. In **Choose the view**, select the **View**. The card appears at the top. If the view uses sections, the card gets its own section. Only dashboards edited in the UI are listed. YAML dashboards and the automatic overview stay unchanged. This is why the option is missing at first in a new Home Assistant.
- **No, I will add the card myself** skips placement. The [manual placement instructions](Quick-Start#2-add-the-card-to-a-dashboard) include a YAML example.

Later, use **Configure → 🏠 Intercom & card → 🧩 Show the card (sidebar page or dashboard)** to add or remove the sidebar page or add the card to more views. Remove cards from dashboard views in the dashboard editor.

### Removing an old manual card resource

If you previously configured a manual card resource:
1. Remove the old `/local/chatassistant/chatassistant-card.js` dashboard resource or `extra_module_url` entry.
2. Restart with the current integration first. It migrates legacy snapshots from `/config/www/chatassistant/history/` to `/config/chatassistant/snapshots/`. Once you have verified the move, you can remove the old directory.

## 5. Install Optional Apps via App Repository

Four optional features use Home Assistant apps bundled directly in this repository:

| App | Folder | Purpose | Guide |
| :--- | :--- | :--- | :--- |
| **Telefon (ChatAssistant)** | `addon/telefon` | FRITZ!Box & SIP landline | [Landline via FRITZ!Box](Landline-via-FRITZBox) |
| **WAHA WhatsApp (ChatAssistant)** | `addon/waha` | WhatsApp module as a linked device | [Messenger Modules](Messenger-Modules#setting-up-whatsapp) |
| **Signal (ChatAssistant)** | `addon/signal` | Signal module (`signal-cli-rest-api`) | [Messenger Modules](Messenger-Modules#setting-up-signal) |
| **Babyphone (ChatAssistant)** | `addon/babyphone` | Detect crying in the audio of a camera | [Baby monitor](Baby-Monitor#without-a-tablet-the-baby-monitor-app) |

**Install via Add-on Repository (recommended):**

[![Add Repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)

Or open **Settings → Apps → App store → ⋮ → Repositories**, add `https://github.com/nukleuz80/ha_chatassistant`, and install the desired app directly from the store.

Before starting the apps, set `secret` for Telefon and `api_key` for WAHA in the app options (at least 16 characters each). Use the matching value in each module’s settings. Signal and WAHA ports are hidden from the LAN by default.

### Without an app store: apps via Docker on another machine

The integration reaches the apps by address and port, so they can also run on a NAS, mini PC or server – for **Home Assistant Container/Core** without an app store, or to take load off the HA machine. The folder [`docker/`](https://github.com/nukleuz80/ha_chatassistant/tree/main/docker) contains a ready `docker-compose.yml`:

1. Copy the `docker/` folder including `.env.example` to the machine and change into that folder. Start only the services you need. Restrict access to the ports to your trusted network.
2. **Telefon (ChatAssistant)** – Copy `telefon/options.example.json` to `telefon/options.json`. Enter your SIP details and a `secret` of at least 16 characters. Set `listen_lan` to `true` for a separate machine. On ARM64, run `export TELEFON_BASE=ghcr.io/home-assistant/aarch64-base:3.22` before the first start. Run `docker compose up -d telefon`. The container uses host networking and needs free ports for AMI (`5038/tcp`), WebSocket (`8188/tcp`), SIP (`5070/udp` and `5070/tcp`) and RTP (`10000–10200/udp`). The `sip_port` option sets the remote SIP port (default `5060`).
3. **Signal (ChatAssistant)** – Run `docker compose up -d signal`. The API on port `8080` has no password protection.
4. **WAHA WhatsApp (ChatAssistant)** – Copy `.env.example` to `.env` and set `WAHA_API_KEY` (at least 16 characters). On ARM64, replace the image `devlikeapro/waha:gows` in `docker-compose.yml` with `devlikeapro/waha:gows-arm`. Run `docker compose up -d waha` (port `3000`).

Under **Configure**, select the relevant module. Replace `APP-HOST` with the address of the Docker host.

| Module | Fields |
| :--- | :--- |
| **📞 Phone** | Enable **Use the landline**, set **Address of the app** to `APP-HOST` and enter `secret` under **Secret (as in the app)**. |
| **💬 Messengers → Signal** | Turn on **Signal module enabled** and set **Address of the Signal app** to `http://APP-HOST:8080`. |
| **💬 Messengers → WhatsApp** | Turn on **WhatsApp module enabled**, set **WAHA app address** to `http://APP-HOST:3000` and enter `WAHA_API_KEY` under **WAHA app API key**. |

**Images and updates** – Both Signal deployments use `bbernhard/signal-cli-rest-api:0.102`. The WAHA app uses `devlikeapro/waha:gows-2026.11.1` on AMD64 and `devlikeapro/waha:gows-arm-2026.11.1` on ARM64. The Compose file uses the unversioned tags above. Update individual services with `docker compose pull signal && docker compose up -d signal` (substitute `waha` in both commands for WhatsApp). For Telefon, use `docker compose build --pull telefon && docker compose up -d telefon` with the same base as on first start.

## 6. Optional `configuration.yaml` Allowlist

For sending local visitor snapshots (e.g., via `telegram_bot`) and using `chatassistant.transcribe` on files outside `/media`:

```yaml
homeassistant:
  allowlist_external_dirs:
    - /config/chatassistant
```

## 7. Removing ChatAssistant

To completely remove ChatAssistant from Home Assistant:

1. **Delete the integration:** Go to **Settings → Devices & services → ChatAssistant → ⋮ → Delete** and confirm. This removes the config entry, all entities, and the optional sidebar panel. Remove any cards added to dashboards manually or during setup in the dashboard editor.
2. **Remove integration files:**
   - **Installed via Marketplace:** Open the Marketplace, choose **ChatAssistant → ⋮ → Remove**.
   - **Manual installation:** Delete the `/config/custom_components/chatassistant/` directory.
3. **Remove optional apps / containers (if used):** Uninstall the optional apps (*Telefon*, *WAHA WhatsApp*, *Signal*, *Babyphone*) under **Settings → Apps**, or stop and remove their Docker containers.
4. **Restart Home Assistant.**
5. **Clean up stored data (optional):** Local data (settings, call logs, friends, starred messages, transcripts, and ringtones in `/config/.storage/chatassistant*`, as well as snapshots/media in `/config/chatassistant/`) is preserved when deleting the integration and can be removed manually if no longer needed. Your own baby monitor pictures and music are in Home Assistant's media under `babyphone/pictures` and `babyphone/music`. If you added `/config/chatassistant` to `allowlist_external_dirs` in `configuration.yaml`, remove that line as well.

## Next Steps

* 🚀 Up and running in 5 minutes: [Quick Start](Quick-Start)
* 🌐 Remote access via Nabu Casa, Cloudflare or Tailscale: [Tailscale Access in 5 Steps](Friends-and-Remote-Connections#tailscale-access-in-5-steps)
* 🎛️ All options explained: [Settings](Settings)
