from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
import io
import json
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockUser,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.long_transcripts import TRANSCRIPT_PART_MAX
from custom_components.chatassistant.transcripts import (
    format_transcript,
    save_transcript,
    transcript_dir,
)
from custom_components.chatassistant.weekly_review import (
    CONF_WEEKLY_REVIEW_AGENT,
    CONF_WEEKLY_REVIEW_DAY,
    CONF_WEEKLY_REVIEW_ENABLED,
    CONF_WEEKLY_REVIEW_TIME,
    REVIEW_STORE_KEY,
    SERVICE_WEEKLY_REVIEW,
)
from homeassistant.components import conversation
from homeassistant.components.conversation.chat_log import async_subscribe_chat_logs
from homeassistant.const import EVENT_CALL_SERVICE, EVENT_SERVICE_REGISTERED
from homeassistant.core import (
    Context,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers.intent import IntentResponse, IntentResponseErrorCode
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.file import WriteError

AGENT = "conversation.test_review"
ENABLED_OPTIONS = {
    CONF_WEEKLY_REVIEW_ENABLED: True,
    CONF_WEEKLY_REVIEW_DAY: "monday",
    CONF_WEEKLY_REVIEW_TIME: "18:00:00",
    CONF_WEEKLY_REVIEW_AGENT: AGENT,
}


@pytest.fixture(autouse=True)
def _isolate_config_dir(hass: HomeAssistant, tmp_path: Path) -> None:
    """Keep the transcript files in a per-test directory."""
    hass.config.config_dir = str(tmp_path)


async def _setup(hass: HomeAssistant, **options: str | bool) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = MockConfigEntry(
        domain=DOMAIN, options=options, unique_id=DOMAIN, minor_version=2
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _agent_response(summary: str, *points: str) -> conversation.ConversationResult:
    response = IntentResponse(language="de")
    response.async_set_speech(
        "```json\n" + json.dumps({"summary": summary, "open_points": points}) + "\n```"
    )
    return conversation.ConversationResult(response=response)


class _ReviewAgent(conversation.ConversationEntity):
    """Stand in for an HA text agent that uses the standard ChatLog API."""

    supported_languages = "*"
    _attr_name = "Test review"
    llm_api: str | None = None
    stream_reply = False

    def __init__(self, process: AsyncMock) -> None:
        self.process = process

    async def _async_handle_message(
        self, user_input: conversation.ConversationInput, chat_log: conversation.ChatLog
    ) -> conversation.ConversationResult:
        await chat_log.async_provide_llm_data(
            user_input.as_llm_context("ollama"), self.llm_api
        )
        assert chat_log.llm_api is None
        assert chat_log.content[-1].content == user_input.text
        result = await self.process(user_input)
        reply = result.response.speech.get("plain", {}).get("speech")
        if self.stream_reply:

            async def deltas() -> AsyncIterator[conversation.AssistantContentDeltaDict]:
                yield {"role": "assistant", "content": reply}

            async for _ in chat_log.async_add_delta_content_stream(AGENT, deltas()):
                pass
        else:
            chat_log.async_add_assistant_content_without_tools(
                conversation.AssistantContent(agent_id=AGENT, content=reply)
            )
        assert chat_log.content[-1].content == reply
        return result


def _mock_agent(
    monkeypatch: pytest.MonkeyPatch,
    *,
    control: bool = False,
    llm_api: str | None = None,
    stream_reply: bool = False,
) -> AsyncMock:
    process = AsyncMock(
        return_value=_agent_response(
            "Der Balkon wird neu bepflanzt.",
            "Erde kaufen",
            "Töpfe zählen",
            "Erde kaufen",
        )
    )
    monkeypatch.setattr(
        _ReviewAgent._async_handle_message,
        "__module__",
        "homeassistant.components.ollama.conversation",
    )
    agent = _ReviewAgent(process)
    if control:
        agent._attr_supported_features = conversation.ConversationEntityFeature.CONTROL
    agent.llm_api = llm_api
    agent.stream_reply = stream_reply
    monkeypatch.setattr(conversation, "async_get_agent", Mock(return_value=agent))
    return process


async def _save(hass: HomeAssistant, offset: timedelta, text: str) -> None:
    stamp = (dt_util.utcnow() + offset).timestamp()
    transcript = format_transcript(
        "Testgespräch", [{"sender": "Station A", "text": text, "time": stamp}]
    )
    await hass.async_add_executor_job(save_transcript, hass, transcript)


async def _call(hass: HomeAssistant, context: Context | None = None) -> ServiceResponse:
    return await hass.services.async_call(
        DOMAIN,
        SERVICE_WEEKLY_REVIEW,
        blocking=True,
        return_response=True,
        context=context,
    )


@pytest.mark.freeze_time("2026-01-05T16:59:50Z")
async def test_default_off_and_options(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = await _setup(hass, **{CONF_WEEKLY_REVIEW_AGENT: AGENT})
    agent = _mock_agent(monkeypatch)
    hass.states.async_set(AGENT, "idle")
    await _save(hass, -timedelta(hours=1), "Protokoll bei ausgeschalteter Option")

    with pytest.raises(ServiceValidationError) as error:
        await _call(hass)
    assert error.value.translation_key == "weekly_review_disabled"
    freezer.tick(timedelta(days=6, seconds=12))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    agent.assert_not_called()
    assert REVIEW_STORE_KEY not in hass_storage
    assert "chatassistant.call_transcripts" not in hass_storage

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "intelligence"}
    )
    form = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "weekly_review"}
    )
    defaults = form["data_schema"]({})
    assert defaults[CONF_WEEKLY_REVIEW_ENABLED] is False
    invalid = await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_WEEKLY_REVIEW_ENABLED: True}
    )
    assert invalid["errors"] == {
        CONF_WEEKLY_REVIEW_AGENT: "weekly_review_agent_required"
    }
    done = await hass.config_entries.options.async_configure(
        form["flow_id"], ENABLED_OPTIONS
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == ENABLED_OPTIONS
    await hass.async_block_till_done()


@pytest.mark.freeze_time("2026-01-05T17:00:00Z")
async def test_service_returns_and_stores_review(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    hass_storage: dict[str, Any],
    hass_read_only_user: MockUser,
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    await _save(hass, -timedelta(days=8), "Text außerhalb des Zeitraums")
    await _save(hass, -timedelta(days=7), "Erde kaufen")
    await _save(hass, -timedelta(days=1), "Töpfe zählen")
    await _save(hass, timedelta(hours=1), "Zukünftiges Protokoll")

    async def get_ideas(call: ServiceCall) -> ServiceResponse:
        assert call.data == {"status": "active"}
        return {"ideas": [{"text": "Erde kaufen", "category": "Garten"}]}

    hass.services.async_register(
        "brainstorm", "get_ideas", get_ideas, supports_response=SupportsResponse.ONLY
    )
    add_idea = AsyncMock()
    hass.services.async_register("brainstorm", "add_idea", add_idea)
    events = async_capture_events(hass, EVENT_CALL_SERVICE)

    with pytest.raises(Unauthorized):
        await _call(hass, Context(user_id=hass_read_only_user.id))
    agent.assert_not_called()

    result = await _call(hass)

    agent.assert_awaited_once()
    prompt = agent.await_args.args[0].text
    assert prompt.index("Erde kaufen") < prompt.index("Töpfe zählen")
    assert "außerhalb des Zeitraums" not in prompt
    assert "Zukünftiges Protokoll" not in prompt
    add_idea.assert_not_called()
    assert [(event.data["domain"], event.data["service"]) for event in events] == [
        (DOMAIN, SERVICE_WEEKLY_REVIEW),
        (DOMAIN, SERVICE_WEEKLY_REVIEW),
        ("brainstorm", "get_ideas"),
    ]
    assert result == {
        "period_start": (dt_util.now() - timedelta(days=7)).isoformat(),
        "period_end": dt_util.now().isoformat(),
        "transcript_count": 2,
        "summary": "Der Balkon wird neu bepflanzt.",
        "open_points": [
            {
                "text": "Erde kaufen",
                "in_brainstorm": True,
                "brainstorm_category": "Garten",
            },
            {
                "text": "Töpfe zählen",
                "in_brainstorm": False,
                "brainstorm_category": None,
            },
        ],
    }
    stored = dict(hass_storage[REVIEW_STORE_KEY]["data"])
    assert stored.pop("write_id")
    assert stored == result


@pytest.mark.parametrize("control", [True, False])
async def test_review_rejects_agents_with_tools(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, control: bool
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    process = _mock_agent(monkeypatch, control=control, llm_api="assist")
    await _save(hass, -timedelta(days=1), "Privates Testprotokoll")

    with pytest.raises(ServiceValidationError) as error:
        await _call(hass)
    assert error.value.translation_key == "ai_agent_unsafe"
    process.assert_not_called()


async def test_review_keeps_provider_logs_and_errors_private(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    private_text = "Privates Testprotokoll"
    await _save(hass, -timedelta(days=1), private_text)
    caplog.set_level(logging.DEBUG)
    provider_logger = logging.getLogger("test_review_provider")
    dedicated_log = io.StringIO()
    handler = logging.StreamHandler(dedicated_log)
    provider_logger.addHandler(handler)
    monkeypatch.setattr(provider_logger, "propagate", False)
    started = asyncio.Event()
    finish = asyncio.Event()

    async def fail(request: conversation.ConversationInput) -> None:
        provider_logger.debug("Prompt %s", request.text)
        started.set()
        await finish.wait()
        raise RuntimeError(request.text)

    agent.side_effect = fail
    try:
        review = asyncio.create_task(_call(hass))
        await asyncio.wait_for(started.wait(), timeout=5)
        provider_logger.debug("Other conversation still logs")
        finish.set()
        with pytest.raises(HomeAssistantError) as error:
            await review
    finally:
        provider_logger.removeHandler(handler)
    assert error.value.translation_key == "weekly_review_failed"
    assert private_text not in str(error.value)
    assert private_text not in caplog.text
    assert "Summarize these call transcripts" not in caplog.text
    assert private_text not in dedicated_log.getvalue()
    assert "Other conversation still logs" in dedicated_log.getvalue()


@pytest.mark.parametrize("stream_reply", [False, True])
@pytest.mark.parametrize("provider_error", [False, True])
async def test_review_chat_log_keeps_echoed_transcript_private(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    stream_reply: bool,
    provider_error: bool,
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    process = _mock_agent(monkeypatch, stream_reply=stream_reply)
    # Core 2026.11 also publishes replies from the async append method.
    core_append = Mock(side_effect=AssertionError("Core append publishes content"))
    monkeypatch.setattr(
        conversation.ChatLog, "async_add_assistant_content", core_append
    )
    private_text = "Privates Testprotokoll mit Markierung"
    await _save(hass, -timedelta(days=1), private_text)
    process.return_value = _agent_response(private_text)
    if provider_error:
        process.return_value.response.async_set_error(
            IntentResponseErrorCode.UNKNOWN, private_text
        )
    caplog.set_level(logging.DEBUG)
    published: list[dict[str, Any]] = []
    unsubscribe = async_subscribe_chat_logs(
        hass, lambda _id, _type, data: published.append(data)
    )
    try:
        if provider_error:
            with pytest.raises(HomeAssistantError) as error:
                await _call(hass)
            assert error.value.translation_key == "weekly_review_failed"
            assert private_text not in str(error.value)
        else:
            assert (await _call(hass))["summary"] == private_text
    finally:
        unsubscribe()

    process.assert_awaited_once()
    core_append.assert_not_called()
    assert private_text in process.await_args.args[0].text
    assert private_text not in repr(published)
    # The test harness prints its in-memory Store contents while saving a result.
    assert all(
        private_text not in record.getMessage()
        for record in caplog.records
        if record.name != "pytest_homeassistant_custom_component.common"
    )


async def test_review_logs_only_file_id_when_index_cannot_read_transcript(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    private_text = "Privates Testprotokoll"
    await _save(hass, -timedelta(days=1), private_text)
    folder = transcript_dir(hass)
    [path] = await hass.async_add_executor_job(lambda: list(folder.glob("call_*.txt")))
    read_text = Path.read_text

    def fail_read(file: Path, *args: Any, **kwargs: Any) -> str:
        if file == path:
            raise OSError(private_text)
        return read_text(file, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fail_read)
    caplog.set_level(logging.DEBUG)

    result = await _call(hass)

    assert result["transcript_count"] == 0
    assert path.name in caplog.text
    assert private_text not in caplog.text


@pytest.mark.parametrize(
    ("end", "expected_start", "expected_end"),
    [
        (
            "2026-03-29T16:00:00Z",
            "2026-03-22T18:00:00+01:00",
            "2026-03-29T18:00:00+02:00",
        ),
        (
            "2026-10-25T17:00:00Z",
            "2026-10-18T18:00:00+02:00",
            "2026-10-25T18:00:00+01:00",
        ),
    ],
)
async def test_review_window_keeps_local_time_across_dst(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    freezer: FrozenDateTimeFactory,
    end: str,
    expected_start: str,
    expected_end: str,
) -> None:
    freezer.move_to(end)
    await hass.config.async_set_time_zone("Europe/Berlin")
    await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    start_offset = timedelta(
        seconds=dt_util.as_timestamp(expected_start) - dt_util.utcnow().timestamp()
    )
    await _save(hass, start_offset - timedelta(minutes=1), "Vor dem Fenster")
    await _save(hass, start_offset, "Genau am Fensterstart")

    result = await _call(hass)

    assert result["period_start"] == expected_start
    assert result["period_end"] == expected_end
    assert result["transcript_count"] == 1
    agent.assert_awaited_once()
    prompt = agent.await_args.args[0].text
    assert "Genau am Fensterstart" in prompt
    assert "Vor dem Fenster" not in prompt


@pytest.mark.freeze_time("2026-01-04T16:59:50Z")
async def test_schedule_and_unload(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    await _save(hass, -timedelta(hours=1), "Gespräch für den Zeitplan")

    async def tick(delta: timedelta) -> None:
        freezer.tick(delta)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    await tick(timedelta(seconds=12))
    agent.assert_not_called()
    await tick(timedelta(days=1, seconds=-8))
    agent.assert_not_called()
    await tick(timedelta(seconds=8))
    agent.assert_awaited_once()
    stored = hass_storage[REVIEW_STORE_KEY]["data"]
    assert stored["transcript_count"] == 1
    assert stored["period_end"].endswith("+01:00")

    await tick(timedelta(days=7))
    agent.assert_awaited_once()
    next_review = hass_storage[REVIEW_STORE_KEY]["data"]
    assert next_review["period_end"] != stored["period_end"]
    assert next_review["transcript_count"] == 0
    assert next_review["summary"] == ""
    assert next_review["open_points"] == []

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.services.has_service(DOMAIN, SERVICE_WEEKLY_REVIEW)
    await tick(timedelta(days=7))
    agent.assert_awaited_once()
    assert hass_storage[REVIEW_STORE_KEY]["data"] == next_review


async def test_weekly_review_service_without_entry(hass: HomeAssistant) -> None:
    """Service is registered in async_setup and raises translated error without entry."""
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})
    assert hass.services.has_service(DOMAIN, SERVICE_WEEKLY_REVIEW)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass)
    assert err.value.translation_domain == DOMAIN
    assert err.value.translation_key == "not_loaded"


async def test_service_lifecycle_on_entry_reload(hass: HomeAssistant) -> None:
    entry = await _setup(hass, **ENABLED_OPTIONS)
    assert hass.services.has_service(DOMAIN, SERVICE_WEEKLY_REVIEW)
    assert (await _call(hass))["transcript_count"] == 0

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.services.has_service(DOMAIN, SERVICE_WEEKLY_REVIEW)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass)
    assert err.value.translation_domain == DOMAIN
    assert err.value.translation_key == "not_loaded"

    reg_events = async_capture_events(hass, EVENT_SERVICE_REGISTERED)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, SERVICE_WEEKLY_REVIEW)
    assert (await _call(hass))["transcript_count"] == 0
    assert not any(
        ev.data.get("domain") == DOMAIN and ev.data.get("service") == SERVICE_WEEKLY_REVIEW
        for ev in reg_events
    )


async def test_unload_cancels_running_review(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    await _save(hass, -timedelta(hours=1), "Laufende Auswertung")
    started = asyncio.Event()
    hold = asyncio.Event()

    async def wait_for_agent(_request: conversation.ConversationInput) -> None:
        started.set()
        await hold.wait()

    agent.side_effect = wait_for_agent
    task = asyncio.create_task(_call(hass))
    await asyncio.wait_for(started.wait(), timeout=5)
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_review_merges_batches_and_keeps_last_result_on_agent_error(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, hass_storage: dict[str, Any]
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    parts = [
        _agent_response("Erde für den Balkon wurde eingeplant.", "Erde kaufen"),
        _agent_response("Die Erde wurde schon gekauft.", "Töpfe zählen"),
    ]
    agent.side_effect = [
        *parts,
        _agent_response(
            "Die Erde wurde gekauft. Die Töpfe fehlen noch.", "Töpfe zählen"
        ),
    ]
    await _save(
        hass, -timedelta(hours=1), "Anfang " + ("x" * 99 + "\n") * (TRANSCRIPT_PART_MAX // 100) + " Ende"
    )

    result = await _call(hass)
    assert result["transcript_count"] == 1
    first, last, merge = [call.args[0].text for call in agent.await_args_list]
    assert "Anfang " in first
    assert last.endswith(" Ende\n")
    instruction, parts = merge.split("\n\n", 1)
    assert "chronological order" in instruction
    assert "Remove points resolved in a later part" in instruction
    assert json.loads(parts) == [
        {
            "summary": "Erde für den Balkon wurde eingeplant.",
            "open_points": ["Erde kaufen"],
        },
        {
            "summary": "Die Erde wurde schon gekauft.",
            "open_points": ["Töpfe zählen"],
        },
    ]
    assert result["summary"] == "Die Erde wurde gekauft. Die Töpfe fehlen noch."
    assert [point["text"] for point in result["open_points"]] == ["Töpfe zählen"]
    stored = hass_storage[REVIEW_STORE_KEY]["data"]
    agent.side_effect = [*parts, RuntimeError("Private Anbietermeldung")]

    with pytest.raises(HomeAssistantError) as error:
        await _call(hass)
    assert error.value.translation_key == "weekly_review_failed"
    assert "Private Anbietermeldung" not in str(error.value)
    assert hass_storage[REVIEW_STORE_KEY]["data"] == stored


@pytest.mark.freeze_time("2026-01-05T17:00:00Z")
async def test_review_reports_store_write_error_even_on_identical_retry(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    hass_storage: dict[str, Any],
) -> None:
    await _setup(hass, **ENABLED_OPTIONS)
    agent = _mock_agent(monkeypatch)
    await _save(hass, -timedelta(days=1), "Privates Testprotokoll")
    result = await _call(hass)
    stored = hass_storage[REVIEW_STORE_KEY]["data"]
    write = Store._async_write_data

    async def fail_review_write(store: Store, data: dict[str, Any]) -> None:
        if store.key == REVIEW_STORE_KEY:
            raise WriteError("Testfehler beim Schreiben")
        await write(store, data)

    with monkeypatch.context() as storage_patch:
        storage_patch.setattr(Store, "_async_write_data", fail_review_write)
        with pytest.raises(HomeAssistantError) as error:
            await _call(hass)

    assert agent.await_count == 2
    assert error.value.translation_key == "weekly_review_save_failed"
    assert result["summary"] not in str(error.value)
    assert "Privates Testprotokoll" not in str(error.value)
    assert hass_storage[REVIEW_STORE_KEY]["data"] == stored
