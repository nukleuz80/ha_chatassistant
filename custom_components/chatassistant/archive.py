"""Local SQLite message archive & WhatsApp export importer (v2.43.0).

Stores messenger history locally inside ``.storage/chatassistant_archive.sqlite3``
to support unlimited history scrolling, instant cross-chat search, and
importing exported WhatsApp ``.txt`` / ``.zip`` chats without cloud storage.
"""
from __future__ import annotations

import asyncio
import base64
from collections import OrderedDict
from collections.abc import Callable
from contextlib import closing
from copy import deepcopy
from datetime import datetime
import hashlib
import io
import json
import logging
from pathlib import Path
import re
import sqlite3
import threading
import time
from typing import Any, cast
import zipfile

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

ARCHIVE_DB_NAME = "chatassistant_archive.sqlite3"
MAX_IMPORT_BYTES = 20 * 1024 * 1024  # 20 MB cap on uploaded export payload


def message_timestamp(value: float | str | None) -> float:
    """Read both gateway ISO timestamps and the archive's Unix seconds."""
    if not value:
        return 0
    try:
        return float(value)
    except ValueError:
        try:
            return datetime.fromisoformat(cast(str, value)).timestamp()
        except ValueError:
            return 0

# WhatsApp export line patterns:
# iOS:     [04.12.26, 14:23:05] Max: Hallo   or  [12/4/26, 2:23:05 PM] Max: Hi
# Android: 04.12.26, 14:23 - Max: Hallo    or  12/04/2026, 2:23 PM - Max: Hi
# ISO:     2026-12-04 14:23 - Max: Hallo
_WA_LINE_RE = re.compile(
    r"^[\u200e\u200f]*"
    r"(?:\[)?(\d{1,4}[./-]\d{1,2}[./-]\d{1,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)(?:\]\s*|\s+-\s+)"
    r"(.+)$"
)
_WA_OMITTED = ("<medien ausgeschlossen>", "<media omitted>", "bild weggelassen", "image omitted", "video omitted")


def _parse_wa_timestamp(date_s: str, time_s: str) -> int:
    """Best-effort parse of German, US, or ISO WhatsApp export timestamps to Unix seconds."""
    d_clean = date_s.strip()
    t_clean = time_s.strip().upper().replace("\u202f", " ")
    sep = "." if "." in d_clean else ("-" if "-" in d_clean else "/")
    date_fmts: list[str]
    if sep == "." and len(d_clean.split(".")[0]) <= 2:
        date_fmts = ["%d.%m.%Y", "%d.%m.%y"]
    elif sep == "-" and len(d_clean.split("-")[0]) == 4:
        date_fmts = ["%Y-%m-%d"]
    elif sep == "/":
        date_fmts = ["%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%m/%d/%y"]
    else:
        date_fmts = ["%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%y"]

    time_fmts = ["%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"]
    for df in date_fmts:
        for tf in time_fmts:
            try:
                return int(datetime.strptime(f"{d_clean} {t_clean}", f"{df} {tf}").timestamp())
            except ValueError:
                continue
    return int(time.time())


def _extract_whatsapp_text(raw_bytes: bytes, filename: str) -> str:
    """Extract UTF-8 chat text from raw .txt or .zip WhatsApp export bytes."""
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise ValueError("export_too_large")
    is_zip = filename.lower().endswith(".zip") or raw_bytes[:4] == b"PK\x03\x04"
    if not is_zip:
        return raw_bytes.decode("utf-8-sig", errors="replace")
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        txt_members = [
            info for info in zf.infolist()
            if not info.is_dir() and info.filename.lower().endswith(".txt")
        ]
        if not txt_members:
            raise ValueError("no_txt_in_zip")
        chosen = next(
            (m for m in txt_members if m.filename.rsplit("/", 1)[-1].lower() == "_chat.txt"),
            max(txt_members, key=lambda m: m.file_size),
        )
        if chosen.file_size > MAX_IMPORT_BYTES:
            raise ValueError("export_too_large")
        return zf.read(chosen).decode("utf-8-sig", errors="replace")


def parse_whatsapp_export(
    text: str,
    *,
    chat_id: str,
    chat_name: str = "",
    module: str = "whatsapp",
    self_names: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Parse exported WhatsApp chat text into canonical ChatAssistant message dicts."""
    if not text:
        return []
    own_lower = {s.strip().casefold() for s in (self_names or set()) if s.strip()} | {"du", "you", "ich", "me"}
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for idx, line in enumerate(text.splitlines()):
        cleaned = line.lstrip("\ufeff\u200e\u200f")
        match = _WA_LINE_RE.match(cleaned)
        if not match:
            if current is not None:
                current["text"] = f"{current['text']}\n{cleaned}".strip()
            continue

        if current is not None:
            entries.append(current)

        date_s, time_s, rest = match.groups()
        ts = _parse_wa_timestamp(date_s, time_s)
        if ": " in rest:
            sender, body = rest.split(": ", 1)
            sender = sender.strip()
        else:
            sender = "System"
            body = rest.strip()

        body_clean = body.strip().lstrip("\u200e\u200f")
        lower_body = body_clean.lower()
        media = "other" if any(marker in lower_body for marker in _WA_OMITTED) else None
        is_out = sender.casefold() in own_lower
        digest = hashlib.sha1(f"{chat_id}:{ts}:{idx}:{sender}:{body_clean[:64]}".encode("utf-8", "replace")).hexdigest()[:16]
        current = {
            "module": module,
            "chat_id": str(chat_id),
            "chat_name": chat_name or str(chat_id),
            "id": f"wa_imp_{digest}",
            "ts": ts,
            "out": is_out,
            "sender": sender,
            "text": body_clean,
            "media": media,
            "read": True,
            "sort": ts * 1000 + (idx % 1000),
            "cursor": f"arch:{ts}",
            "anchor": f"arch:{ts}",
            "reply": None,
            "file": None,
        }

    if current is not None:
        entries.append(current)
    return entries


class MessageArchive:
    """Thread-safe SQLite message archive stored under .storage/ (v2.43.0)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize paths and settings."""
        self._hass = hass
        self._path = Path(hass.config.path(".storage", ARCHIVE_DB_NAME))
        self._lock = threading.RLock()
        self._pending_edits: OrderedDict[
            tuple[str, str, str], tuple[str, str | None, str]
        ] = OrderedDict()
        self.enabled = False
        self.retention_days = 0
        # Messages that must never be stored, set by the one-time texts
        self.skip: Callable[[dict[str, Any]], bool] | None = None
        self._backup_paused = False
        self._backup_resume_event: asyncio.Event | None = None
        self._backup_buffer: list[tuple[list[dict[str, Any]], str]] = []
        self._backup_ops_buffer: list[tuple[str, tuple[Any, ...]]] = []

    def configure(self, enabled: bool, retention_days: int = 0) -> None:
        """Update passive archiving and retention settings."""
        self.enabled = bool(enabled)
        self.retention_days = max(0, int(retention_days or 0))

    def _connect(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                pk INTEGER PRIMARY KEY AUTOINCREMENT,
                module TEXT NOT NULL,
                chat_id TEXT NOT NULL,
                chat_name TEXT DEFAULT '',
                msg_id TEXT NOT NULL,
                ts INTEGER NOT NULL,
                out INTEGER NOT NULL DEFAULT 0,
                sender TEXT DEFAULT '',
                text TEXT DEFAULT '',
                media TEXT DEFAULT '',
                file_name TEXT DEFAULT '',
                sort_key INTEGER NOT NULL DEFAULT 0,
                edited_at TEXT,
                edit_updated_at TEXT,
                deleted INTEGER NOT NULL DEFAULT 0,
                poll_json TEXT,
                contact_json TEXT,
                animation_kind TEXT,
                group_event_json TEXT,
                expires_at INTEGER,
                UNIQUE(module, chat_id, msg_id)
            )
            """
        )
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(messages)")}
        if "edited_at" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN edited_at TEXT")
        if "edit_updated_at" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN edit_updated_at TEXT")
        if "deleted" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN deleted INTEGER DEFAULT 0")
        if "poll_json" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN poll_json TEXT")
        if "contact_json" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN contact_json TEXT")
        if "animation_kind" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN animation_kind TEXT")
        if "group_event_json" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN group_event_json TEXT")
        if "expires_at" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN expires_at INTEGER")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS message_deletions (
                module TEXT NOT NULL, chat_id TEXT NOT NULL, msg_id TEXT NOT NULL,
                PRIMARY KEY (module, chat_id, msg_id)
            ) WITHOUT ROWID"""
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_arch_chat_ts ON messages(module, chat_id, ts DESC, pk DESC)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_arch_ts ON messages(ts DESC)")
        return conn

    @staticmethod
    def _row_to_msg(row: sqlite3.Row) -> dict[str, Any]:
        ts = int(row["ts"])
        poll = None
        raw_poll = row["poll_json"] if "poll_json" in row.keys() else None  # noqa: SIM118
        if not row["deleted"] and isinstance(raw_poll, str) and raw_poll:
            try:
                poll = json.loads(raw_poll)
            except ValueError:
                poll = None
        item: dict[str, Any] = {
            "module": row["module"],
            "chat_id": row["chat_id"],
            "chat_name": row["chat_name"] or row["chat_id"],
            "id": row["msg_id"],
            "ts": ts,
            "out": bool(row["out"]),
            "sender": row["sender"] or "",
            "text": row["text"] or "",
            "deleted": bool(row["deleted"]),
            "edited_at": row["edited_at"],
            "edit_updated_at": row["edit_updated_at"],
            "media": row["media"] or None,
            "read": True,
            "sort": int(row["sort_key"] or ts),
            "cursor": f"arch:{ts}:{row['pk']}",
            "anchor": f"arch:{ts}:{row['pk']}",
            "reply": None,
            "file": {"name": row["file_name"]} if row["file_name"] else None,
            "archived": True,
        }
        if poll is not None:
            item["poll"] = poll
        if not item["deleted"]:
            if raw_contact := row["contact_json"]:
                try:
                    contact = json.loads(raw_contact)
                    if isinstance(contact, dict):
                        item["contact"] = contact
                except ValueError:
                    _LOGGER.debug("Invalid archived contact metadata")
            if row["animation_kind"] in ("sticker", "gif"):
                item["kind"] = row["animation_kind"]
            elif row["media"] == "sticker":
                item["kind"] = "sticker"
            raw_ge = row["group_event_json"] if "group_event_json" in row.keys() else None  # noqa: SIM118
            if isinstance(raw_ge, str) and raw_ge:
                try:
                    ge = json.loads(raw_ge)
                    if isinstance(ge, dict):
                        item["group_event"] = ge
                except ValueError:
                    _LOGGER.debug("Invalid archived group_event metadata")
            raw_exp = row["expires_at"] if "expires_at" in row.keys() else None  # noqa: SIM118
            if isinstance(raw_exp, int) and raw_exp > 0:
                eph: dict[str, int] = {"expires_at": raw_exp}
                if raw_exp > ts:
                    eph["seconds"] = raw_exp - ts
                item["ephemeral"] = eph
        return item

    @staticmethod
    def _purge_expired(conn: sqlite3.Connection, now: int | None = None) -> int:
        cutoff = int(time.time()) if now is None else int(now)
        cur = conn.execute(
            "DELETE FROM messages WHERE expires_at IS NOT NULL AND expires_at <= ?",
            (cutoff,),
        )
        return cur.rowcount

    @staticmethod
    def _extract_expires_at(message: dict[str, Any], ts: int) -> int | None:
        eph = message.get("ephemeral")
        raw_exp: Any = None
        if isinstance(eph, dict):
            raw_exp = eph.get("expires_at")
            if raw_exp is None and eph.get("seconds") is not None and ts > 0:
                try:
                    sec = int(eph["seconds"])
                except (TypeError, ValueError):
                    sec = 0
                if sec > 0:
                    raw_exp = ts + sec
        if raw_exp is None:
            raw_exp = message.get("expires_at")
        if raw_exp is None:
            return None
        try:
            exp = int(raw_exp)
        except (TypeError, ValueError):
            return None
        return exp if exp > 0 else None

    def _record_sync(self, messages: list[dict[str, Any]], chat_name: str = "") -> int:
        if not messages:
            return 0
        with self._lock, self._connect() as conn:
            return self._record(conn, messages, chat_name)

    def _record(
        self, conn: sqlite3.Connection, messages: list[dict[str, Any]],
        chat_name: str = "",
    ) -> int:
        from .messenger.base import deleted_message

        inserted = 0
        now = int(time.time())
        for m in messages:
            if m.get("view_once"):
                continue
            mod = str(m.get("module") or "").strip()
            cid = str(m.get("chat_id") or "").strip()
            mid = str(m.get("id") or "").strip()
            if not mod or not cid or not mid:
                continue
            key = mod, cid, mid
            ts = int(message_timestamp(m.get("ts")))
            expires_at = self._extract_expires_at(m, ts)
            if expires_at is not None and expires_at <= now:
                conn.execute(
                    "DELETE FROM messages WHERE module = ? AND chat_id = ? AND msg_id = ?",
                    key,
                )
                continue
            deleted = bool(m.get("deleted")) or self._was_deleted(conn, key)
            if deleted:
                m = deleted_message(m)
            text = str(m.get("text") or "")
            edited_at = m.get("edited_at")
            updated_at = m.get("edit_updated_at") or edited_at
            pending = self._pending_edits.get(key)
            if (
                not deleted and pending
                and message_timestamp(pending[2]) >= message_timestamp(updated_at)
            ):
                text, edited_at, updated_at = pending
            file_info = m.get("file")
            if not isinstance(file_info, dict):
                file_info = {}
            poll_raw = m.get("poll")
            poll_json = (
                json.dumps(poll_raw, ensure_ascii=False)
                if not deleted and isinstance(poll_raw, dict)
                else None
            )
            contact = m.get("contact")
            contact_json = (
                json.dumps(contact, ensure_ascii=False)
                if isinstance(contact, dict)
                else None
            )
            kind = m.get("kind")
            animation = kind if kind in ("sticker", "gif") else None
            group_event = m.get("group_event")
            group_event_json = (
                json.dumps(group_event, ensure_ascii=False)
                if not deleted and isinstance(group_event, dict)
                else None
            )
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO messages
                (module, chat_id, chat_name, msg_id, ts, out, sender, text,
                 media, file_name, sort_key, edited_at, edit_updated_at, deleted,
                 poll_json, contact_json, animation_kind, group_event_json, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mod,
                    cid,
                    str(chat_name or m.get("chat_name") or ""),
                    mid,
                    ts,
                    1 if m.get("out") else 0,
                    str(m.get("sender") or "")[:120],
                    text,
                    str(m.get("media") or ""),
                    str(file_info.get("name") or "")[:200],
                    int(m.get("sort") or ts),
                    edited_at,
                    updated_at,
                    int(deleted),
                    poll_json,
                    contact_json,
                    animation,
                    group_event_json,
                    expires_at,
                ),
            )
            inserted += cur.rowcount
            if not cur.rowcount and deleted:
                self._clear_messages(conn, mod, cid, mid)
            elif not cur.rowcount and updated_at:
                self._update_edit(conn, key, text, edited_at, updated_at)
            if not cur.rowcount and not deleted and (contact_json or animation):
                conn.execute(
                    """UPDATE messages
                       SET contact_json = COALESCE(?, contact_json),
                           animation_kind = COALESCE(?, animation_kind)
                       WHERE module = ? AND chat_id = ? AND msg_id = ? AND deleted = 0
                    """,
                    (contact_json, animation, *key),
                )
        return inserted

    @staticmethod
    def _was_deleted(conn: sqlite3.Connection, key: tuple[str, str, str]) -> bool:
        from .messenger.base import deletion_ids, telegram_channel

        module, chat_id, message_id = key
        scope = chat_id
        if module == "telegram" and not telegram_channel(chat_id):
            scope = ""
        return conn.execute(
            """SELECT 1 FROM message_deletions
               WHERE module = ? AND chat_id IN (?, ?) AND msg_id IN (?, ?)""",
            (module, chat_id, scope, *deletion_ids(module, message_id)),
        ).fetchone() is not None

    @staticmethod
    def _clear_messages(
        conn: sqlite3.Connection, module: str, chat_id: str, message_id: str
    ) -> None:
        from .messenger.base import deletion_id

        target = deletion_id(module, message_id)

        candidates = (
            ("true" + target, "false" + target)
            if module == "whatsapp" and target.startswith("_")
            else (target, target)
        )
        # A channel-less Telegram deletion only addresses account-wide IDs.
        conn.execute(
            """UPDATE messages
               SET deleted = 1, text = '', media = '', file_name = '',
                   edited_at = NULL, edit_updated_at = NULL, poll_json = NULL,
                   contact_json = NULL, animation_kind = NULL
               WHERE module = ? AND (
                   chat_id = ? OR (? = 'telegram' AND ? = ''
                       AND CAST(chat_id AS INTEGER) >= -1000000000000)
               ) AND (msg_id IN (?, ?) OR (? = 'whatsapp' AND (
                   substr(msg_id, 1, length(?) + 1) = ? || '_'
                   OR substr(msg_id, 1, length(?) + 1) = ? || '_')))""",
            (
                module, chat_id, module, chat_id, *candidates, module,
                candidates[0], candidates[0], candidates[1], candidates[1],
            ),
        )

    def _delete_sync(
        self, module: str, chat_id: str, message_id: str, messages: list[dict[str, Any]]
    ) -> None:
        from .messenger.base import deletion_id, deletion_ids, telegram_channel

        with self._lock, self._connect() as conn:
            target = deletion_id(module, message_id)
            conn.execute(
                "INSERT OR IGNORE INTO message_deletions VALUES (?, ?, ?)",
                (module, chat_id, target),
            )
            self._clear_messages(conn, module, chat_id, message_id)
            for key in list(self._pending_edits):
                mod, cid, mid = key
                if mod == module and target in deletion_ids(mod, mid) and (
                    cid == chat_id
                    or (module == "telegram" and not chat_id and not telegram_channel(cid))
                ):
                    del self._pending_edits[key]
            self._record(conn, messages)

    async def async_delete(
        self, module: str, chat_id: str, message_id: str, messages: list[dict[str, Any]]
    ) -> None:
        """Store a deletion and clear the archived content in one transaction."""
        if self._backup_paused:
            self._backup_ops_buffer.append(
                ("delete", (module, chat_id, message_id, list(messages)))
            )
            return
        await self._hass.async_add_executor_job(
            self._delete_sync, module, chat_id, message_id, messages
        )

    def _deletions_sync(self) -> set[tuple[str, str, str]]:
        if not self._path.exists():
            return set()
        with self._lock, self._connect() as conn:
            return {tuple(row) for row in conn.execute(
                "SELECT module, chat_id, msg_id FROM message_deletions"
            )}

    async def async_deletions(self) -> set[tuple[str, str, str]]:
        """Read stored deletions before connecting the gateways."""
        return await self._hass.async_add_executor_job(self._deletions_sync)

    @staticmethod
    def _update_edit(
        conn: sqlite3.Connection, key: tuple[str, str, str], text: str,
        edited_at: str | None, updated_at: str,
    ) -> int:
        return conn.execute(
            """
            UPDATE messages SET text = ?, edited_at = ?, edit_updated_at = ?
            WHERE module = ? AND chat_id = ? AND msg_id = ? AND deleted = 0
              AND (COALESCE(edit_updated_at, edited_at) IS NULL
                   OR julianday(COALESCE(edit_updated_at, edited_at)) <= julianday(?))
            """,
            (text, edited_at, updated_at, *key, updated_at),
        ).rowcount

    def _edit_sync(
        self, key: tuple[str, str, str], text: str,
        edited_at: str | None, updated_at: str,
    ) -> None:
        with self._lock, self._connect() as conn:
            if self._was_deleted(conn, key):
                return
            if self._update_edit(conn, key, text, edited_at, updated_at):
                return
            # The edit can arrive before an in-flight history or message insert.
            previous = self._pending_edits.get(key)
            if (
                previous is None
                or message_timestamp(previous[2]) <= message_timestamp(updated_at)
            ):
                self._pending_edits[key] = (text, edited_at, updated_at)
                self._pending_edits.move_to_end(key)
                if len(self._pending_edits) > 2000:
                    self._pending_edits.popitem(last=False)

    async def async_edit(
        self, module: str, chat_id: str, message_id: str,
        text: str, edited_at: str | None, edit_updated_at: str | None = None,
    ) -> None:
        """Refresh an archived message without inserting a second message."""
        if updated_at := edit_updated_at or edited_at:
            if self._backup_paused:
                self._backup_ops_buffer.append(
                    ("edit", (module, chat_id, message_id, text, edited_at, updated_at))
                )
                return
            await self._hass.async_add_executor_job(
                self._edit_sync,
                (module, chat_id, message_id), text, edited_at, updated_at,
            )

    def _update_poll_sync(
        self, module: str, chat_id: str, message_id: str, poll: dict[str, Any]
    ) -> None:
        if not self._path.exists():
            return
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE messages SET poll_json = ?
                WHERE module = ? AND chat_id = ? AND msg_id = ? AND deleted = 0
                """,
                (json.dumps(poll, ensure_ascii=False), module, str(chat_id), str(message_id)),
            )

    async def async_update_poll(
        self, module: str, chat_id: str, message_id: str, poll: dict[str, Any]
    ) -> None:
        """Persist updated poll results for an archived poll message."""
        if self._backup_paused:
            self._backup_ops_buffer.append(
                ("poll", (module, chat_id, message_id, deepcopy(poll)))
            )
            return
        await self._hass.async_add_executor_job(
            self._update_poll_sync, module, chat_id, message_id, poll
        )

    def _get_poll_sync(
        self, module: str, chat_id: str, message_id: str
    ) -> dict[str, Any] | None:
        if not self._path.exists():
            return None
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT poll_json FROM messages
                WHERE module = ? AND chat_id = ? AND msg_id = ? AND deleted = 0
                  AND (expires_at IS NULL OR expires_at > ?)
                """,
                (module, str(chat_id), str(message_id), int(time.time())),
            ).fetchone()
        if not row:
            return None
        raw = row["poll_json"]
        if isinstance(raw, str) and raw:
            try:
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, dict) else None
            except ValueError:
                return None
        return None

    async def async_get_poll(
        self, module: str, chat_id: str, message_id: str
    ) -> dict[str, Any] | None:
        """Return stored poll dict for a message if present in archive."""
        if not self.enabled:
            return None
        return await self._hass.async_add_executor_job(
            self._get_poll_sync, module, chat_id, message_id
        )

    def _get_messages_by_ids_sync(
        self, module: str, chat_id: str, message_ids: list[str]
    ) -> list[dict[str, Any]]:
        if not self._path.exists() or not message_ids:
            return []
        placeholders = ",".join("?" for _ in message_ids)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM messages
                WHERE module = ? AND chat_id = ? AND deleted = 0
                  AND (expires_at IS NULL OR expires_at > ?)
                  AND msg_id IN ({placeholders})
                """,
                (module, str(chat_id), int(time.time()), *map(str, message_ids)),
            ).fetchall()
        by_id = {str(r["msg_id"]): self._row_to_msg(r) for r in rows}
        return [by_id[str(mid)] for mid in message_ids if str(mid) in by_id]

    async def async_get_messages_by_ids(
        self, module: str, chat_id: str, message_ids: list[str]
    ) -> list[dict[str, Any]]:
        """Return archived messages for the requested IDs in order."""
        if not self.enabled or not message_ids:
            return []
        return await self._hass.async_add_executor_job(
            self._get_messages_by_ids_sync, module, chat_id, message_ids
        )

    async def async_record(self, message: dict[str, Any], chat_name: str = "") -> int:
        """Persist a single message dict into SQLite."""
        return await self.async_record_many([message], chat_name)

    async def async_record_many(self, messages: list[dict[str, Any]], chat_name: str = "") -> int:
        """Persist multiple messages in one transaction."""
        if self.skip is not None:
            messages = [message for message in messages if not self.skip(message)]
        if not messages:
            return 0
        if self._backup_paused:
            self._backup_buffer.append((list(messages), chat_name))
            return 0
        return await self._hass.async_add_executor_job(self._record_sync, messages, chat_name)

    def _context_sync(
        self, module: str, chat_id: str, message_id: str
    ) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        with self._lock, self._connect() as conn:
            self._purge_expired(conn)
            hit = conn.execute(
                """SELECT * FROM messages
                   WHERE module = ? AND chat_id = ? AND msg_id = ? AND deleted = 0""",
                (module, chat_id, message_id),
            ).fetchone()
            if hit is None:
                return []
            # Use the same total order as archive pagination, even within a second.
            key = (module, chat_id, hit["ts"], hit["pk"])
            older = conn.execute(
                """SELECT * FROM messages
                   WHERE module = ? AND chat_id = ? AND (ts, pk) < (?, ?)
                   ORDER BY ts DESC, pk DESC LIMIT 20""",
                key,
            ).fetchall()
            newer = conn.execute(
                """SELECT * FROM messages
                   WHERE module = ? AND chat_id = ? AND (ts, pk) > (?, ?)
                   ORDER BY ts, pk LIMIT 20""",
                key,
            ).fetchall()
        return [self._row_to_msg(row) for row in [*reversed(older), hit, *newer]]

    async def async_context(
        self, module: str, chat_id: str, message_id: str
    ) -> list[dict[str, Any]]:
        """Read a local hit and up to 20 neighbours on each side, oldest first."""
        return await self._hass.async_add_executor_job(
            self._context_sync, module, chat_id, message_id
        )

    def _get_messages_sync(
        self, module: str, chat_id: str, limit: int, before: str | float | None,
        deleted_only: bool = False,
    ) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        before_ts: int | None = None
        before_pk: int | None = None
        if isinstance(before, str) and before.startswith("arch:"):
            parts = before.split(":")
            if len(parts) >= 2 and parts[1].isdigit():
                before_ts = int(parts[1])
            if len(parts) >= 3 and parts[2].isdigit():
                before_pk = int(parts[2])
        elif isinstance(before, (int, float)):
            before_ts = int(before)

        with self._lock, self._connect() as conn:
            self._purge_expired(conn)
            deletion_filter = "AND deleted = 1" if deleted_only else ""
            if before_ts is not None and before_pk is not None:
                rows = conn.execute(
                    f"""
                    SELECT * FROM messages
                    WHERE module = ? AND chat_id = ?
                      {deletion_filter}
                      AND (ts < ? OR (ts = ? AND pk < ?))
                    ORDER BY ts DESC, pk DESC
                    LIMIT ?
                    """,
                    (module, str(chat_id), before_ts, before_ts, before_pk, limit),
                ).fetchall()
            elif before_ts is not None:
                rows = conn.execute(
                    f"""
                    SELECT * FROM messages
                    WHERE module = ? AND chat_id = ? AND ts < ?
                      {deletion_filter}
                    ORDER BY ts DESC, pk DESC
                    LIMIT ?
                    """,
                    (module, str(chat_id), before_ts, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""
                    SELECT * FROM messages
                    WHERE module = ? AND chat_id = ?
                      {deletion_filter}
                    ORDER BY ts DESC, pk DESC
                    LIMIT ?
                    """,
                    (module, str(chat_id), limit),
                ).fetchall()
        # Return oldest first matching MessengerModule contract
        return [self._row_to_msg(r) for r in reversed(rows)]

    async def async_get_messages(
        self,
        module: str,
        chat_id: str,
        limit: int = 40,
        before: str | float | None = None,
        *,
        deleted_only: bool = False,
    ) -> list[dict[str, Any]]:
        """Read archived messages of a chat, oldest first."""
        return await self._hass.async_add_executor_job(
            self._get_messages_sync, module, str(chat_id), limit, before, deleted_only
        )

    def _search_sync(
        self,
        query: str,
        module: str | None,
        chat_id: str | None,
        limit: int,
        modules: list[str] | None = None,
        before: float | None = None,
    ) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        q = query.strip()
        if len(q) < 2:
            return []
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        clauses = ["(LOWER(text) LIKE LOWER(?) ESCAPE '\\' OR LOWER(sender) LIKE LOWER(?) ESCAPE '\\')"]
        clauses.append("deleted = 0")
        params: list[Any] = [pattern, pattern]
        if module:
            clauses.append("module = ?")
            params.append(module)
        elif modules:
            placeholders = ", ".join("?" for _ in modules)
            clauses.append(f"module IN ({placeholders})")
            params.extend(modules)
        if chat_id:
            clauses.append("chat_id = ?")
            params.append(str(chat_id))
        if before is not None:
            clauses.append("ts <= ?")
            params.append(int(before))
        params.append(limit)
        sql = f"SELECT * FROM messages WHERE {' AND '.join(clauses)} ORDER BY ts DESC, pk DESC LIMIT ?"
        with self._lock, self._connect() as conn:
            self._purge_expired(conn)
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_msg(r) for r in rows]

    async def async_search(
        self,
        query: str,
        *,
        module: str | None = None,
        modules: list[str] | None = None,
        chat_id: str | None = None,
        limit: int = 50,
        before: float | None = None,
    ) -> list[dict[str, Any]]:
        """Case-insensitive search across one chat or the entire SQLite archive."""
        return await self._hass.async_add_executor_job(
            self._search_sync, query, module, chat_id, limit, modules, before
        )

    def _list_chats_sync(self, module: str | None, limit: int) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        module_filter = "AND module = ?" if module else ""
        params = (module, limit) if module else (limit,)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT module, chat_id,
                       MAX(CASE WHEN chat_name != '' THEN chat_name ELSE chat_id END) AS name,
                       COUNT(*) AS count,
                       MAX(ts) AS last_ts
                FROM messages
                WHERE (expires_at IS NULL OR expires_at > ?)
                {module_filter}
                GROUP BY module, chat_id
                ORDER BY last_ts DESC
                LIMIT ?
                """,
                (int(time.time()), *params),
            ).fetchall()
        return [
            {
                "module": r["module"],
                "id": r["chat_id"],
                "name": r["name"] or r["chat_id"],
                "count": int(r["count"]),
                "last_ts": int(r["last_ts"]),
                "archived": True,
            }
            for r in rows
        ]

    async def async_list_chats(self, module: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        """List archived chats sorted by most recent message."""
        return await self._hass.async_add_executor_job(self._list_chats_sync, module, limit)

    async def async_matching_chat_references(
        self,
        reference: Callable[[str, str], str | None],
        wanted: set[str],
    ) -> set[str]:
        """Find durable chat references without loading message contents or names."""
        return await self._hass.async_add_executor_job(
            self._matching_chat_references, reference, wanted
        )

    def _matching_chat_references(
        self, reference: Callable[[str, str], str | None], wanted: set[str]
    ) -> set[str]:
        if not self._path.exists():
            return set()
        matched: set[str] = set()
        with self._lock, closing(self._connect()) as conn:
            for module, chat_id in conn.execute(
                """SELECT DISTINCT module, chat_id FROM messages
                   WHERE expires_at IS NULL OR expires_at > ?""",
                (int(time.time()),),
            ):
                key = reference(module, chat_id)
                if key is not None and key in wanted:
                    matched.add(key)
                    if matched == wanted:
                        break
        return matched

    async def async_import_whatsapp(
        self,
        content_base64: str,
        filename: str,
        *,
        chat_id: str = "",
        chat_name: str = "",
        self_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """Parse and store a WhatsApp .txt or .zip export into SQLite."""
        raw_b64 = content_base64.split(",", 1)[-1]
        raw_bytes = base64.b64decode(raw_b64, validate=True)

        def _parse() -> tuple[list[dict[str, Any]], str, str]:
            text = _extract_whatsapp_text(raw_bytes, filename)
            stem = Path(filename).stem
            derived_name = re.sub(r"^WhatsApp[- ]Chat (?:mit|with)\s+", "", stem, flags=re.IGNORECASE).strip() or "WhatsApp-Import"
            final_name = (chat_name or derived_name)[:80]
            final_id = chat_id.strip() or f"import_{hashlib.sha1(final_name.encode()).hexdigest()[:10]}"
            msgs = parse_whatsapp_export(
                text,
                chat_id=final_id,
                chat_name=final_name,
                module="whatsapp",
                self_names=set(self_names or []),
            )
            return msgs, final_id, final_name

        msgs, final_id, final_name = await self._hass.async_add_executor_job(_parse)
        while self._backup_paused and self._backup_resume_event is not None:
            await self._backup_resume_event.wait()
        inserted = await self._hass.async_add_executor_job(
            self._record_sync, msgs, final_name
        )
        return {
            "parsed": len(msgs),
            "inserted": inserted,
            "chat_id": final_id,
            "chat_name": final_name,
            "module": "whatsapp",
        }

    def _checkpoint_sync(self) -> None:
        """Wait for any in-flight write and truncate the SQLite WAL file."""
        if not self._path.exists():
            return
        with self._lock:
            conn = sqlite3.connect(self._path, timeout=15)
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                conn.close()

    def _flush_backup_sync(
        self,
        buffered: list[tuple[list[dict[str, Any]], str]],
        ops: list[tuple[str, tuple[Any, ...]]],
    ) -> int:
        """Persist buffered messages and ops accumulated during backup."""
        if not buffered and not ops:
            return 0
        written = 0
        with self._lock:
            conn = self._connect()
            try:
                with conn:
                    for messages, chat_name in buffered:
                        written += self._record(conn, messages, chat_name)
            finally:
                conn.close()
        for op, args in ops:
            if op == "delete":
                self._delete_sync(*args)
            elif op == "poll":
                self._update_poll_sync(*args)
            elif op == "edit":
                mod, cid, mid, text, edited_at, updated_at = args
                self._edit_sync((mod, cid, mid), text, edited_at, updated_at)
        return written

    async def async_begin_backup(self) -> None:
        """Pause archive writes/imports, wait for active writes, and truncate WAL."""
        self._backup_paused = True
        if self._backup_resume_event is None:
            self._backup_resume_event = asyncio.Event()
        self._backup_resume_event.clear()
        await self._hass.async_add_executor_job(self._checkpoint_sync)

    async def async_end_backup(self) -> int:
        """Resume archive writes/imports and flush any buffered records."""
        self._backup_paused = False
        if self._backup_resume_event is not None:
            self._backup_resume_event.set()
        buffered = self._backup_buffer
        ops = self._backup_ops_buffer
        self._backup_buffer = []
        self._backup_ops_buffer = []
        if not buffered and not ops:
            return 0
        return await self._hass.async_add_executor_job(
            self._flush_backup_sync, buffered, ops
        )

    def _stats_sync(self) -> dict[str, Any]:
        db_bytes = self._path.stat().st_size if self._path.exists() else 0
        if not self._path.exists():
            return {
                "enabled": self.enabled,
                "retention_days": self.retention_days,
                "total_messages": 0,
                "total_chats": 0,
                "db_bytes": 0,
            }
        with self._lock, self._connect() as conn:
            self._purge_expired(conn)
            row = conn.execute(
                "SELECT COUNT(*) AS msgs, COUNT(DISTINCT module || ':' || chat_id) AS chats FROM messages"
            ).fetchone()
        return {
            "enabled": self.enabled,
            "retention_days": self.retention_days,
            "total_messages": int(row["msgs"]) if row else 0,
            "total_chats": int(row["chats"]) if row else 0,
            "db_bytes": db_bytes,
        }

    async def async_stats(self) -> dict[str, Any]:
        """Return archive counts and DB file size."""
        return await self._hass.async_add_executor_job(self._stats_sync)

    def _chat_counts_sync(self, module: str, chat_id: str) -> dict[str, int]:
        if not self._path.exists():
            return {"media": 0, "documents": 0, "links": 0}
        from .messenger.base import classify_message_kind

        counts = {"media": 0, "documents": 0, "links": 0}
        with self._lock, self._connect() as conn:
            self._purge_expired(conn)
            rows = conn.execute(
                """
                SELECT media, file_name, text
                FROM messages
                WHERE module = ? AND chat_id = ? AND deleted = 0
                """,
                (module, str(chat_id)),
            ).fetchall()
        for row in rows:
            msg = {
                "media": row["media"] or None,
                "file": {"name": row["file_name"]} if row["file_name"] else None,
                "text": row["text"] or "",
            }
            kind = classify_message_kind(msg)
            if kind == "media":
                counts["media"] += 1
            elif kind == "document":
                counts["documents"] += 1
            elif kind == "link":
                counts["links"] += 1
        return counts

    async def async_chat_counts(self, module: str, chat_id: str) -> dict[str, int]:
        """Return archived media, document, and link counts for one chat."""
        return await self._hass.async_add_executor_job(
            self._chat_counts_sync, module, str(chat_id)
        )

    def _prune_sync(self, days: int | None = None) -> int:
        if not self._path.exists():
            return 0
        ttl = self.retention_days if days is None else days
        with self._lock, self._connect() as conn:
            removed = self._purge_expired(conn)
            if ttl > 0:
                cutoff = int(time.time() - ttl * 86400)
                cur = conn.execute("DELETE FROM messages WHERE ts < ?", (cutoff,))
                removed += cur.rowcount
            return removed

    async def async_prune(self) -> int:
        """Delete messages older than retention_days (when > 0)."""
        return await self._hass.async_add_executor_job(self._prune_sync)

    def _clear_sync(self, module: str | None, chat_id: str | None) -> int:
        if not self._path.exists():
            return 0
        with self._lock, self._connect() as conn:
            if module and chat_id:
                cur = conn.execute("DELETE FROM messages WHERE module = ? AND chat_id = ?", (module, chat_id))
            elif module:
                cur = conn.execute("DELETE FROM messages WHERE module = ?", (module,))
            else:
                cur = conn.execute("DELETE FROM messages")
            return cur.rowcount

    async def async_clear(self, module: str | None = None, chat_id: str | None = None) -> int:
        """Delete archived messages (optionally scoped to module/chat)."""
        return await self._hass.async_add_executor_job(self._clear_sync, module, chat_id)
