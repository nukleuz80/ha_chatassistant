"""Options: show selected sensors to a friend's Home Assistant (v1.2.0)."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
)
from homeassistant.util import dt as dt_util

from ..family_alerts import shared_friend
from ..friends import Friend
from ..shared_entities import (
    CONF_SHARED_ENTITIES,
    KINDS,
    MAX_DAYS,
    MAX_ENTITIES,
    is_shareable,
    mirrored_entity_ids,
    own_state,
    reference_for,
)
from ..texts import home_text
from .common import _OptionsBase


class SharingOptionsMixin(_OptionsBase):
    """Choose a friend, choose the sensors, done."""

    _share_friend_id: str | None = None

    def _shared_friends(self) -> dict[str, Friend]:
        runtime = self._runtime_data()
        friends = runtime.session_manager.friends.friends if runtime else {}
        return {key: f for key, f in friends.items() if shared_friend(f)}

    async def async_step_share_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose one of the friends of the household."""
        friends = self._shared_friends()
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            if user_input.get("friend") in friends:
                self._share_friend_id = user_input["friend"]
                return await self.async_step_share_entities_select()
            if self._back:
                return self._menu(self._parent)
            errors["friend"] = "family_friend_required"
        elif len(friends) == 1:
            self._share_friend_id = next(iter(friends))
            return await self.async_step_share_entities_select()
        return self.async_show_form(
            step_id="share_entities",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Optional("friend"): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=f.friend_id, label=f.name)
                                for f in friends.values()
                            ]
                        )
                    )
                }
            ),
        )

    async def async_step_share_entities_select(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the sensors for this friend and how long to share them."""
        friend = self._shared_friends().get(self._share_friend_id or "")
        if friend is None:
            return await self.async_step_share_entities()
        saved = {
            key: value
            for key, value in self.config_entry.options.get(
                CONF_SHARED_ENTITIES, {}
            ).items()
            if key in self._shared_friends()
        }
        settings = saved.get(friend.friend_id, {})
        chosen = [
            entity_id
            for reference in settings.get("entities", [])
            if (entity_id := own_state(self.hass, reference)[0])
        ]
        until = settings.get("until")
        mirrored = mirrored_entity_ids(self.hass, self.config_entry.entry_id)
        errors: dict[str, str] = {}
        refused: list[str] = []
        if user_input is not None:
            self._read_form(user_input)
            chosen = user_input.get("entities", [])
            until = user_input.get("until")
            refused = [
                entity_id
                for entity_id in chosen
                if entity_id in mirrored or not is_shareable(self.hass.states.get(entity_id))
            ]
            if refused:
                errors["entities"] = "share_not_possible"
            elif len(chosen) > MAX_ENTITIES:
                errors["entities"] = "share_too_many"
            # A dict without sensors ends the sharing, whatever the date says
            today = dt_util.now().date()
            if chosen and until and until < today.isoformat():
                errors["until"] = "share_until_past"
            elif chosen and until and until > (today + timedelta(MAX_DAYS)).isoformat():
                errors["until"] = "share_until_far"
            if not errors:
                saved.pop(friend.friend_id, None)
                if chosen:
                    saved[friend.friend_id] = {
                        "entities": [reference_for(self.hass, e) for e in chosen],
                        **({"until": until} if until else {}),
                    }
                return self._save({CONF_SHARED_ENTITIES: saved})
        runtime = self._runtime_data()
        sharing = runtime.session_manager.remote.sharing if runtime else None
        status = sharing.status(friend.friend_id) if sharing else "none"
        return self.async_show_form(
            step_id="share_entities_select",
            errors=errors,
            description_placeholders={
                "friend": friend.name,
                "status": home_text(self.hass, f"share_status_{status}"),
                "refused": ", ".join(refused),
                "max": str(MAX_ENTITIES),
            },
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        "entities", description={"suggested_value": chosen}
                    ): EntitySelector(
                        EntitySelectorConfig(
                            domain=list(KINDS), multiple=True, exclude_entities=mirrored
                        )
                    ),
                    vol.Optional(
                        "until", description={"suggested_value": until}
                    ): DateSelector(),
                }
            ),
        )
