"""Verification tests for local SQLite message archive & WhatsApp import (v2.43.0)."""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
import re
import time
import zipfile

from test_live_call_log import _setup

from custom_components.chatassistant.archive import (
    MessageArchive,
    parse_whatsapp_export,
)
from custom_components.chatassistant.const import (
    CONF_ARCHIVE_ENABLED,
    CONF_ARCHIVE_RETENTION_DAYS,
    DOMAIN,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

REPO_ROOT = Path(__file__).resolve().parents[2]
CARD_JS = REPO_ROOT / "custom_components/chatassistant/cards/chatassistant-card.js"
MANIFEST_JSON = REPO_ROOT / "custom_components/chatassistant/manifest.json"


def test_parse_whatsapp_export_formats_and_media() -> None:
    """Parser handles DE Android, iOS brackets, US AM/PM, multiline, and omitted media."""
    sample = (
        "\ufeff04.12.26, 14:23 - Anna: Hallo Familie\n"
        "Hier ist noch eine zweite Zeile.\n"
        "[04.12.2026, 14:25:10] Du: Super Idee!\n"
        "12/04/2026, 2:30 PM - Max: <Medien ausgeschlossen>\n"
    )
    msgs = parse_whatsapp_export(sample, chat_id="import_fam", chat_name="Familie")
    assert len(msgs) == 3

    assert msgs[0]["sender"] == "Anna"
    assert msgs[0]["out"] is False
    assert "zweite Zeile" in msgs[0]["text"]
    assert msgs[0]["media"] is None

    assert msgs[1]["sender"] == "Du"
    assert msgs[1]["out"] is True
    assert msgs[1]["text"] == "Super Idee!"

    assert msgs[2]["sender"] == "Max"
    assert msgs[2]["media"] == "other"
    assert all(m["id"].startswith("wa_imp_") for m in msgs)


def test_archive_prune_keeps_recent_and_drops_expired(tmp_path: Path, hass: HomeAssistant) -> None:
    """Retention pruning only removes messages older than retention_days."""
    arch = MessageArchive(hass)
    arch._path = tmp_path / "prune.sqlite3"
    arch.configure(True, retention_days=7)

    now = int(time.time())
    old_ts = now - 10 * 86400
    fresh_ts = now - 3600
    inserted = arch._record_sync(
        [
            {"module": "telegram", "chat_id": "1", "id": "old_1", "ts": old_ts, "text": "Alt"},
            {"module": "telegram", "chat_id": "1", "id": "new_1", "ts": fresh_ts, "text": "Neu"},
        ],
        chat_name="Test",
    )
    assert inserted == 2
    deleted = arch._prune_sync()
    assert deleted == 1
    remaining = arch._get_messages_sync("telegram", "1", 10, None)
    assert [m["id"] for m in remaining] == ["new_1"]


async def test_ws_archive_zip_import_pagination_search_and_privacy_opt_in(
    hass: HomeAssistant,
    hass_ws_client,
    tmp_path: Path,
) -> None:
    """Live HA test: privacy default off, opt-in emit recording, zip import, search, pagination, clear."""
    hass.config.config_dir = str(tmp_path)
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]

    # Privacy-by-default: disabled -> emit does not persist
    assert hub.archive.enabled is False
    hub.emit(
        {
            "type": "message",
            "module": "telegram",
            "message": {
                "module": "telegram",
                "chat_id": "42",
                "id": "m_skip",
                "ts": int(time.time()),
                "text": "Geheim nicht archivieren",
                "sender": "Bob",
            },
        }
    )
    await hass.async_block_till_done()
    stats_disabled = await hub.archive.async_stats()
    assert stats_disabled["total_messages"] == 0

    # Enable archiving via options privacy flow
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "data_privacy"}
    )
    assert flow["type"] is FlowResultType.MENU
    step = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "privacy"}
    )
    assert step["type"] is FlowResultType.FORM
    done = await hass.config_entries.options.async_configure(
        step["flow_id"],
        {CONF_ARCHIVE_ENABLED: True, CONF_ARCHIVE_RETENTION_DAYS: 30},
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    hub = hass.data[DOMAIN]["messenger_hub"]
    assert hub.archive.enabled is True

    # With archive enabled, hub.emit persists live incoming messages into SQLite
    hub.emit(
        {
            "type": "message",
            "module": "telegram",
            "message": {
                "module": "telegram",
                "chat_id": "42",
                "id": "m_keep",
                "ts": int(time.time()),
                "text": "Live-Nachricht archiviert",
                "sender": "Bob",
            },
        }
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    live_hits = await hub.archive.async_search("Live-Nachricht archiviert", module="telegram", chat_id="42")
    assert len(live_hits) == 1

    client = await hass_ws_client(hass)

    # Build .zip WhatsApp export containing _chat.txt with 4 messages
    chat_txt = (
        b"01.12.26, 09:00 - Lisa: Guten Morgen Urlaub\n"
        b"01.12.26, 09:05 - Du: Packliste fertig\n"
        b"02.12.26, 10:15 - Lisa: Reisepass eingepackt\n"
        b"02.12.26, 10:16 - Du: Super, bis gleich\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("_chat.txt", chat_txt)
    zip_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/archive/import_whatsapp",
            "filename": "WhatsApp Chat mit Lisa.zip",
            "content_base64": zip_b64,
            "chat_name": "Lisa Urlaub",
        }
    )
    imp = await client.receive_json()
    assert imp["success"] is True
    assert imp["result"]["parsed"] == 4
    assert imp["result"]["inserted"] == 4
    imported_chat_id = imp["result"]["chat_id"]
    assert imported_chat_id.startswith("import_")

    # Re-importing the exact same export deduplicates cleanly
    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/archive/import_whatsapp",
            "filename": "WhatsApp Chat mit Lisa.zip",
            "content_base64": zip_b64,
            "chat_name": "Lisa Urlaub",
        }
    )
    dup = await client.receive_json()
    assert dup["success"] is True
    assert dup["result"]["parsed"] == 4
    assert dup["result"]["inserted"] == 0

    # List archived chats & verify stats
    await client.send_json({"id": 3, "type": "chatassistant/messenger/archive/chats"})
    chats_res = await client.receive_json()
    assert any(c["id"] == imported_chat_id and c["count"] == 4 for c in chats_res["result"]["chats"])

    await client.send_json({"id": 4, "type": "chatassistant/messenger/archive/stats"})
    stats_res = await client.receive_json()
    assert stats_res["result"]["enabled"] is True
    assert stats_res["result"]["total_messages"] >= 4

    # Global archive search & in-chat search both return matching hit
    await client.send_json(
        {"id": 5, "type": "chatassistant/messenger/archive/search", "query": "Reisepass"}
    )
    s_global = await client.receive_json()
    assert len(s_global["result"]["messages"]) == 1
    assert s_global["result"]["messages"][0]["chat_name"] == "Lisa Urlaub"

    await client.send_json(
        {
            "id": 6,
            "type": "chatassistant/messenger/search",
            "module": "whatsapp",
            "chat_id": imported_chat_id,
            "query": "Packliste",
        }
    )
    s_chat = await client.receive_json()
    assert len(s_chat["result"]["messages"]) == 1

    # Paginated reading of imported chat via ws_messages + arch: cursor
    await client.send_json(
        {
            "id": 7,
            "type": "chatassistant/messenger/messages",
            "module": "whatsapp",
            "chat_id": imported_chat_id,
            "limit": 2,
        }
    )
    page1 = await client.receive_json()
    msgs1 = page1["result"]["messages"]
    assert len(msgs1) == 2
    assert msgs1[0]["cursor"].startswith("arch:")

    await client.send_json(
        {
            "id": 8,
            "type": "chatassistant/messenger/messages",
            "module": "whatsapp",
            "chat_id": imported_chat_id,
            "limit": 2,
            "before": msgs1[0]["cursor"],
        }
    )
    page2 = await client.receive_json()
    msgs2 = page2["result"]["messages"]
    assert len(msgs2) == 2
    assert {m["id"] for m in msgs1}.isdisjoint({m["id"] for m in msgs2})

    # Clear archive via WS command
    await client.send_json({"id": 9, "type": "chatassistant/messenger/archive/clear"})
    clr = await client.receive_json()
    assert clr["success"] is True
    assert clr["result"]["deleted"] >= 4

    stats_after = await hub.archive.async_stats()
    assert stats_after["total_messages"] == 0


def test_card_implements_archive_panel_and_version_sync() -> None:
    """Frontend card version matches manifest and exposes archive panel & WhatsApp import."""
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    ver = manifest["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:beta|rc)\.\d+)?", ver)

    src = CARD_JS.read_text(encoding="utf-8")
    m = re.search(r"const CA_VERSION = '([^']+)';", src)
    assert m is not None and m.group(1) == ver

    for symbol in [
        "archive-panel",
        "archive-btn",
        "_openArchive(",
        "_refreshArchive(",
        "_runArchiveSearch(",
        "_importWhatsappArchive(",
        "_openArchivedChat(",
        "chatassistant/messenger/archive/stats",
        "chatassistant/messenger/archive/chats",
        "chatassistant/messenger/archive/search",
        "chatassistant/messenger/archive/import_whatsapp",
    ]:
        assert symbol in src, f"Missing JS symbol: {symbol}"
