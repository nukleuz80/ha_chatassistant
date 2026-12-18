from __future__ import annotations

from pathlib import Path
import time

from test_live_call_log import _setup

from custom_components.chatassistant.const import DOMAIN
from homeassistant.core import HomeAssistant


async def test_archive_context(
    hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, tmp_path: Path
) -> None:
    """Only admins can read a window scoped to the exact module, chat and hit."""
    hass.config.config_dir = str(tmp_path)
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    archive = hub.archive
    request = {
        "type": "chatassistant/messenger/messages",
        "module": "whatsapp",
        "chat_id": "import_demo",
        "archive_context_id": "25",
    }
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    await guest.send_json({"id": 1, **request})
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, **request})
    assert (await client.receive_json())["result"]["messages"] == []

    now = int(time.time())
    rows = [
        {
            "module": "whatsapp",
            "chat_id": "import_demo",
            "id": str(i),
            "ts": now - 5 + i // 10,
            "text": str(i),
        }
        for i in range(51)
    ]
    await archive.async_record_many(
        [
            {**rows[25], "module": "signal"},
            {**rows[25], "chat_id": "import_other"},
            *rows,
        ]
    )
    for seq, (hit, start, stop) in enumerate(
        [(0, 0, 21), (25, 5, 46), (50, 30, 51), (99, 0, 0)], start=2
    ):
        await client.send_json({**request, "id": seq, "archive_context_id": str(hit)})
        messages = (await client.receive_json())["result"]["messages"]
        assert [m["id"] for m in messages] == [str(i) for i in range(start, stop)]
        assert all(m["cursor"].startswith("arch:") for m in messages)

    # A revocation may already be known to the hub before SQLite is updated.
    hub._deleted.add(("whatsapp", "import_demo", "24"))
    await client.send_json({**request, "id": 6, "archive_context_id": "24"})
    assert (await client.receive_json())["result"]["messages"] == []

    await archive.async_delete("whatsapp", "import_demo", "25", [])
    await client.send_json({"id": 7, **request})
    assert (await client.receive_json())["result"]["messages"] == []
