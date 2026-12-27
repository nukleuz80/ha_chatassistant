"""Call transcript files for ChatAssistant (blocking helpers, run in executor)."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
import logging
from pathlib import Path
import re
import secrets
import time
from typing import TYPE_CHECKING, Any, TypeGuard, cast
from uuid import uuid4

from homeassistant.components import conversation
from homeassistant.const import CONF_LLM_HASS_API
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import llm

from .const import DOMAIN, TRANSCRIPT_DIR, TRANSCRIPT_FILENAME_RE, TRANSCRIPT_MAX_FILES

_LOGGER = logging.getLogger(__name__)

BUILTIN_AGENTS = ("", "homeassistant", "conversation.home_assistant")
# These HA providers route device access through ChatLog's LLM API.
_ANALYSIS_PROVIDERS = frozenset(
    {
        "anthropic",
        "google_generative_ai_conversation",
        "litellm",
        "llama_cpp",
        "ollama",
        "open_router",
        "openai_conversation",
        "ovhcloud_ai_endpoints",
    }
)
# These options supply provider tools independently of the HA LLM API.
_PROVIDER_TOOL_OPTIONS = {
    "anthropic": ("code_execution", "web_fetch", "web_search"),
    "google_generative_ai_conversation": ("enable_google_search_tool",),
    "openai_conversation": ("code_interpreter", "web_search"),
}
_PRIVATE_ANALYSIS: ContextVar[bool] = ContextVar("private_analysis", default=False)


@callback
def get_transcript_agent(hass: HomeAssistant, agent_id: str) -> object | None:
    """Look up an agent when the HA conversation component is loaded."""
    if agent_id in BUILTIN_AGENTS or conversation.DOMAIN not in hass.config.components:
        return None
    if TYPE_CHECKING:
        from homeassistant.components.conversation.agent_manager import async_get_agent
    else:
        async_get_agent = conversation.async_get_agent
    return async_get_agent(hass, agent_id)


@callback
def transcript_agent_supported(
    agent: object, *, own_tools: bool = False
) -> TypeGuard[conversation.ConversationEntity]:
    """Check whether HA can run the provider with a private tool-free chat log.

    With own_tools the caller's chat log replaces the tools of the agent, so
    an agent that may control Home Assistant is fine as well.
    """
    if not isinstance(agent, conversation.ConversationEntity):
        return False
    handler = agent._async_handle_message
    module = handler.__module__.split(".")
    can_control_devices = (
        cast(int, agent.supported_features)
        & conversation.ConversationEntityFeature.CONTROL
    )
    supported = (
        len(module) == 4
        and module[:2] == ["homeassistant", "components"]
        and module[2] in _ANALYSIS_PROVIDERS
        and module[3] == "conversation"
        and (own_tools or not can_control_devices)
    )
    if not supported:
        return False

    provider = module[2]
    options = getattr(getattr(agent, "subentry", None), "data", None)
    if provider == "open_router":
        if options is None or options.get("web_search") not in (None, False, "off"):
            return False
        model = getattr(agent, "model", options.get("model", ""))
        return isinstance(model, str) and "online" not in model.split(":")[1:]
    if tool_options := _PROVIDER_TOOL_OPTIONS.get(provider):
        return options is not None and not any(options.get(key) for key in tool_options)
    if own_tools:
        return True
    if provider == "ollama" and (entry := getattr(agent, "entry", None)):
        # Ollama also accepts the API setting at entry level, whereas
        # ConversationEntityFeature.CONTROL only reflects the subentry.
        return options is not None and not options.get(
            CONF_LLM_HASS_API, entry.data.get(CONF_LLM_HASS_API)
        )
    return True


class _TranscriptToolsRequested(Exception):
    """The provider requested a tool or tried to add a tool result."""


class _TranscriptChatLog(conversation.ChatLog):
    """Keep the transcript out of shared HA conversation sessions."""

    def as_dict(self) -> dict[str, Any]:
        """Expose metadata only to conversation log subscribers."""
        return {
            "conversation_id": self.conversation_id,
            "continue_conversation": False,
            "content": [],
            "created": self.created,
        }

    @callback
    def async_add_user_content(self, content: conversation.UserContent) -> None:
        """Append user content only to the private log."""
        self.content.append(content)

    @callback
    def async_add_assistant_content_without_tools(
        self, content: conversation.AssistantContent | conversation.ToolResultContent
    ) -> None:
        """Append a reply locally, without notifying HA chat log subscribers."""
        if not isinstance(content, conversation.AssistantContent) or content.tool_calls:
            raise _TranscriptToolsRequested
        self.content.append(content)

    async def async_add_assistant_content(
        self,
        content: conversation.AssistantContent | conversation.ToolResultContent,
        /,
        tool_call_tasks: dict[str, asyncio.Task[None]] | None = None,
    ) -> AsyncGenerator[conversation.ToolResultContent]:
        """Keep streamed replies local and yield no tool results."""
        if tool_call_tasks:
            raise _TranscriptToolsRequested
        self.async_add_assistant_content_without_tools(content)
        # Core consumes this method as an async generator of tool results.
        tool_result: conversation.ToolResultContent
        for tool_result in ():
            yield tool_result

    def async_trace(self, agent_details: dict[str, Any]) -> None:
        """Keep the transcript out of any active HA conversation trace."""

    async def async_provide_llm_data(
        self,
        llm_context: llm.LLMContext,
        user_llm_hass_api: str | list[str] | llm.API | None = None,
        user_llm_prompt: str | None = None,
        user_extra_system_prompt: str | None = None,
    ) -> None:
        """Validate the live configuration before the provider runs inference."""
        if user_llm_hass_api:
            raise _TranscriptToolsRequested
        await super().async_provide_llm_data(
            llm_context,
            user_llm_prompt=user_llm_prompt,
            user_extra_system_prompt=user_extra_system_prompt,
        )


@contextmanager
def _private_analysis_logs() -> Iterator[None]:
    """Suppress provider and HA payload logging for this task and its children."""
    # HA and provider SDKs may log payloads through root or dedicated handlers.
    # The task context leaves unrelated HA conversations visible.
    def allow_log(_: logging.LogRecord) -> bool:
        return not _PRIVATE_ANALYSIS.get()

    root = logging.getLogger()
    handlers = set(root.handlers)
    for logger in root.manager.loggerDict.copy().values():
        if isinstance(logger, logging.Logger):
            handlers.update(logger.handlers)
    if logging.lastResort is not None:
        handlers.add(logging.lastResort)
    for handler in handlers:
        handler.addFilter(allow_log)
    token = _PRIVATE_ANALYSIS.set(True)
    try:
        yield
    finally:
        _PRIVATE_ANALYSIS.reset(token)
        for handler in handlers:
            handler.removeFilter(allow_log)


async def async_analyze_transcript(
    hass: HomeAssistant,
    agent_id: str,
    text: str,
    context: Context,
    *,
    failure_key: str = "ai_analysis_failed",
    require_answer: bool = False,
    extra_system_prompt: str | None = None,
) -> str:
    """Send text to an eligible agent and expose only local, translated errors."""
    if agent_id in BUILTIN_AGENTS:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="ai_agent_builtin"
        )
    agent = get_transcript_agent(hass, agent_id)
    if agent is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="ai_agent_missing",
            translation_placeholders={"agent": agent_id},
        )
    if not transcript_agent_supported(agent):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="ai_agent_unsafe"
        )

    request = conversation.ConversationInput(
        text=text,
        context=context,
        conversation_id=None,
        device_id=None,
        satellite_id=None,
        language=hass.config.language,
        agent_id=agent_id,
        extra_system_prompt=extra_system_prompt,
    )
    chat_log = _TranscriptChatLog(
        hass,
        uuid4().hex,
        content=[conversation.SystemContent(""), conversation.UserContent(text)],
    )
    try:
        with _private_analysis_logs():
            result = await agent._async_handle_message(request, chat_log)
            response = result.response.as_dict()
    except _TranscriptToolsRequested:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="ai_agent_unsafe"
        ) from None
    except Exception:  # noqa: BLE001 - provider errors can contain private text
        response = {"response_type": "error"}

    if response.get("response_type") == "error":
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=failure_key,
            translation_placeholders={"agent": cast(str, agent.name or agent_id)},
        )
    answer: str = response.get("speech", {}).get("plain", {}).get("speech", "")
    if require_answer and not answer.strip():
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="ai_agent_empty",
            translation_placeholders={"agent": cast(str, agent.name or agent_id)},
        )
    return answer


def transcript_dir(hass: HomeAssistant) -> Path:
    """Return the private transcript directory (not served publicly)."""
    return Path(hass.config.path(*TRANSCRIPT_DIR))


def transcript_path(hass: HomeAssistant, filename: str) -> Path | None:
    """Return the path of a transcript, or None for an invalid name."""
    if not re.match(TRANSCRIPT_FILENAME_RE, filename):
        return None
    return transcript_dir(hass) / filename


def format_transcript(title: str, entries: list[dict[str, Any]]) -> str:
    """Turn transcript entries into readable text with a time per line."""
    started = entries[0].get("time") if entries else None
    head_time = (
        datetime.fromtimestamp(float(started)).strftime("%d.%m.%Y %H:%M")
        if isinstance(started, (int, float))
        else ""
    )
    lines = [f"{title} – {head_time}".rstrip(" –"), ""]
    for entry in entries:
        stamp = entry.get("time")
        clock = (
            datetime.fromtimestamp(float(stamp)).strftime("%H:%M:%S")
            if isinstance(stamp, (int, float))
            else "--:--:--"
        )
        lines.append(f"[{clock}] {entry.get('sender', '?')}: {entry.get('text', '')}")
    return "\n".join(lines) + "\n"


def save_transcript(hass: HomeAssistant, text: str) -> str:
    """Store a transcript under a random name, prune old ones, return the name."""
    directory = transcript_dir(hass)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"call_{int(time.time() * 1000)}_{secrets.token_hex(8)}.txt"
    (directory / filename).write_text(text, encoding="utf-8")

    files = sorted(directory.glob("call_*.txt"), key=lambda p: p.stat().st_mtime)
    for old in files[:-TRANSCRIPT_MAX_FILES]:
        try:
            old.unlink()
        except OSError:
            _LOGGER.warning("Could not prune a transcript file")
    return filename


def read_transcript(hass: HomeAssistant, filename: str) -> str | None:
    """Return the text of a transcript, or None when it does not exist."""
    path = transcript_path(hass, filename)
    if path is None or not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def search_transcripts(
    hass: HomeAssistant,
    visible: list[dict[str, Any]],
    query: str,
    limit: int,
    *,
    skip_title: bool = False,
) -> list[dict[str, Any]]:
    """Read only permitted files in the executor, newest first."""
    needle = query.casefold()
    matches = []
    for item in visible:
        try:
            text = read_transcript(hass, item["filename"])
        except (OSError, UnicodeDecodeError):
            _LOGGER.debug("Skipping unreadable transcript during search")
            continue
        if not text:
            continue
        for line in text.splitlines()[skip_title:]:
            offset = line.casefold().find(needle)
            if offset < 0:
                continue
            # Map the folded position back to the original (e.g. ß becomes ss).
            start = 0
            while offset > 60:
                offset -= len(line[start].casefold())
                start += 1
            matches.append(
                {
                    "link_id": item["link_id"],
                    "title": item["title"],
                    "started": item["started"],
                    "excerpt": line[start : start + 240],
                }
            )
            break
        if len(matches) == limit:
            break
    return matches


def delete_transcript(hass: HomeAssistant, filename: str) -> bool:
    """Delete a transcript; return True when a file was removed."""
    path = transcript_path(hass, filename)
    if path is None or not path.is_file():
        return False
    try:
        path.unlink()
    except OSError:
        _LOGGER.warning("Could not delete transcript %s", filename)
        return False
    return True


def prune_transcripts(
    hass: HomeAssistant, retention_days: int, now: float | None = None
) -> list[str]:
    """Delete transcript files older than retention_days and return removed names."""
    directory = transcript_dir(hass)
    if not directory.is_dir():
        return []
    files = sorted(directory.glob("call_*.txt"), key=lambda p: p.stat().st_mtime)
    removed: list[str] = []
    cutoff = (now or time.time()) - max(0, int(retention_days)) * 86400
    kept: list[Path] = []
    for path in files:
        if retention_days > 0:
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed.append(path.name)
                    continue
            except OSError:
                _LOGGER.warning("Could not prune a transcript file")
        kept.append(path)
    for old in kept[:-TRANSCRIPT_MAX_FILES]:
        try:
            old.unlink()
            removed.append(old.name)
        except OSError:
            _LOGGER.warning("Could not prune a transcript file")
    return removed


def clear_transcripts(hass: HomeAssistant) -> int:
    """Delete every saved call transcript file."""
    directory = transcript_dir(hass)
    if not directory.is_dir():
        return 0
    removed = 0
    for path in directory.glob("call_*.txt"):
        try:
            path.unlink()
            removed += 1
        except OSError:
            _LOGGER.warning("Could not delete a transcript file")
    return removed
