from __future__ import annotations

import asyncio
from pathlib import Path
import sys
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant.messenger import media
from custom_components.chatassistant.messenger.base import OutgoingMedia

RECORDING = OutgoingMedia(b"recording", "clip.mp4", "audio/mp4", "audio")


@pytest.mark.parametrize(
    ("target", "codec", "log", "duration"),
    [
        ("ogg", "libopus", b"time=00:00:02.03\rtime=01:02:03.75", 3724),
        ("aac", "aac", b"", 0),
    ],
)
async def test_voice_conversion(hass, monkeypatch, target, codec, log, duration):
    """Pass seekable input to the configured binary and return voice metadata."""
    ffmpeg = Mock()
    ffmpeg.get_ffmpeg_manager.return_value.binary = "configured-ffmpeg"
    monkeypatch.setitem(sys.modules, "homeassistant.components.ffmpeg", ffmpeg)
    proc = Mock(returncode=0, communicate=AsyncMock(return_value=(b"voice", log)))

    async def start(binary, *args, **kwargs):
        assert binary == "configured-ffmpeg"
        assert args[args.index("-c:a") + 1] == codec
        assert args[-1] == "pipe:1"
        path = Path(args[args.index("-i") + 1])
        assert await hass.async_add_executor_job(path.read_bytes) == RECORDING.data
        return proc

    spawn = AsyncMock(side_effect=start)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    result = await media.async_convert_voice(hass, RECORDING, target)
    assert result == OutgoingMedia(
        b"voice", f"voice.{target}", f"audio/{target}", "voice", duration
    )
    args = spawn.call_args.args
    assert not Path(args[args.index("-i") + 1]).exists()


@pytest.mark.parametrize("failure", ["missing", "timeout", "error", "empty"])
async def test_voice_fallback(hass, monkeypatch, failure):
    """Fall back to the original audio and reap a timed-out process."""
    monkeypatch.setitem(sys.modules, "homeassistant.components.ffmpeg", None)
    proc = Mock(returncode=int(failure == "error"), wait=AsyncMock())
    proc.communicate = AsyncMock(
        return_value=(b"" if failure == "empty" else b"partial", b"error"),
        side_effect=TimeoutError if failure == "timeout" else None,
    )
    spawn = AsyncMock(
        return_value=proc,
        side_effect=FileNotFoundError if failure == "missing" else None,
    )
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    assert await media.async_convert_voice(hass, RECORDING, "ogg") is None
    args = spawn.call_args.args
    assert args[0] == "ffmpeg"
    assert not Path(args[args.index("-i") + 1]).exists()
    if failure == "timeout":
        proc.kill.assert_called_once_with()
        proc.wait.assert_awaited_once()
    else:
        proc.kill.assert_not_called()


def test_cleanup_missing_recording(tmp_path):
    """Cleanup tolerates an already removed recording."""
    media._remove(str(tmp_path / "missing"))
