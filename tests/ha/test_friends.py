"""Unit tests for friend store, invites, PIN encryption, and access control."""
from __future__ import annotations

import time
from unittest.mock import MagicMock

from custom_components.chatassistant.friends import (
    FriendStore,
    InvitePinError,
    clean_friend_name,
    clean_name,
    clean_url,
    decode_invite,
    encode_invite,
    encode_invite_v2,
)
import pytest


def _make_store() -> FriendStore:
    hass = MagicMock()
    store = FriendStore(hass)
    store._save = MagicMock()  # type: ignore[method-assign]
    store._loaded = True
    return store


def test_name_and_url_cleaning() -> None:
    """Test name sanitization and strict URL validation."""
    assert clean_name("  Alice  ") == "Alice"
    assert clean_name("   ", fallback="Fallback") == "Fallback"
    assert clean_friend_name("https://ha.example.org", "https://ha.example.org") == "Freund"

    assert clean_url("https://ha.example.org/") == "https://ha.example.org"
    assert clean_url("http://home.example.org:8123/") == "http://home.example.org:8123"
    assert clean_url("ftp://example.org") is None
    assert clean_url("not-a-url") is None
    assert clean_url("") is None


def test_invite_encoding_and_pin_protection() -> None:
    """Test v1 and PIN-protected v2 invite encoding, decoding, and wrong PIN errors."""
    tok1 = "tok-12345678901234567890"
    tok2 = "tok-45678901234567890123"
    v1 = encode_invite("https://ha.example.org", tok1, "Alice")
    decoded = decode_invite(v1)
    assert decoded == {"url": "https://ha.example.org", "token": tok1, "name": "Alice"}

    v2 = encode_invite_v2("https://ha.example.org", tok2, "Bob", "123456")
    with pytest.raises(InvitePinError) as err_missing:
        decode_invite(v2)
    assert err_missing.value.code == "pin_required"

    with pytest.raises(InvitePinError) as err_wrong:
        decode_invite(v2, pin="999999")
    assert err_wrong.value.code == "invalid_pin"

    assert decode_invite(v2, pin="123456") == {
        "url": "https://ha.example.org",
        "token": tok2,
        "name": "Bob",
    }

    # Corrupted / truncated invite strings return None
    assert decode_invite("invalid-code") is None
    assert decode_invite("CAF1:not-base64!") is None


def test_friend_store_invites_expiry_reuse_and_visibility() -> None:
    """Test invite expiry, single-use redemption, secret lookup, and owner visibility."""
    store = _make_store()
    token = store.create_invite(owner="user-a")

    # Redeem once succeeds; second attempt fails (single-use)
    first = store.redeem_invite(token)
    assert first is not None
    assert first["owner"] == "user-a"
    assert store.redeem_invite(token) is None

    # Expired invite is dropped and cannot be redeemed
    expired_tok = store.create_invite(owner="user-a")
    store._invites[-1]["expires"] = time.time() - 5
    assert store.redeem_invite(expired_tok) is None

    # Friend secret lookup and owner visibility
    f_private = store.add("Alice", "https://alice.example.org", "sec-alice", owner="user-a")
    f_shared = store.add("Family", "https://fam.example.org", "sec-fam", owner=None)
    assert store.by_secret("sec-alice") is f_private
    assert store.by_secret("wrong-secret") is None

    visible_a = store.visible("user-a")
    visible_b = store.visible("user-b")
    assert f_private in visible_a and f_shared in visible_a
    assert f_private not in visible_b and f_shared in visible_b

    # Update & remove
    store.update(f_private, name="Alice New", shared=True)
    assert f_private.name == "Alice New"
    assert f_private in store.visible("user-b")
    store.remove(f_private)
    assert store.by_station(f_private.station_id) is None
