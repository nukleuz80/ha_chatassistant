"""Options step: chats an administrator offers to automations (#771)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from ..const import CONF_ACTION_CONTACTS, STATUS_CONNECTED
from ..messenger_action import (
    MESSENGERS,
    SEND_ERRORS,
    Chat,
    async_list_chats,
    chosen_contacts,
)
from .common import _OptionsBase

_LOGGER = logging.getLogger(__name__)


class ActionContactsOptionsMixin(_OptionsBase):
    """Only chosen chats appear in the action editor, which every user can read."""

    _offered: dict[str, tuple[str, Chat]] | None = None

    async def _action_chats(self) -> dict[str, tuple[str, Chat]]:
        """Chosen chats first, then those of the connected messengers."""
        chats = {
            f"{module}:{chat.chat_id}": (module, chat)
            for module, chat in chosen_contacts(self.config_entry.options)
        }
        runtime = self._runtime_data()
        if runtime is None:
            return chats
        modules = runtime.messenger_hub.modules
        for module in list(modules.values()):
            if module.key not in MESSENGERS or module.status != STATUS_CONNECTED:
                continue
            try:
                listed = await async_list_chats(module)
            except SEND_ERRORS as err:
                _LOGGER.debug(
                    "Chats of %s unavailable (%s)", module.key, type(err).__name__
                )
                continue
            if (
                self._runtime_data() is not runtime
                or modules.get(module.key) is not module
            ):
                return {}
            for chat in listed:
                chats.setdefault(f"{module.key}:{chat.chat_id}", (module.key, chat))
        return chats

    async def async_step_action_contacts(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Choose the chats automations may pick from a list."""
        if user_input is None:
            self._offered = await self._action_chats()
        chats = self._offered
        if not chats:
            return self.async_abort(reason="no_action_contacts")
        if user_input is not None:
            self._read_form(user_input)
            picked = user_input.get("contacts")
            keys = picked if isinstance(picked, list) else []
            return self._save(
                {
                    CONF_ACTION_CONTACTS: [
                        {
                            "module": chats[key][0],
                            "id": chats[key][1].chat_id,
                            "name": chats[key][1].name,
                        }
                        for key in keys
                        if key in chats
                    ]
                }
            )
        saved = [
            f"{module}:{chat.chat_id}"
            for module, chat in chosen_contacts(self.config_entry.options)
        ]
        choices: list[SelectOptionDict] = [
            {"value": key, "label": f"{chat.name} · {MESSENGERS[module]}"}
            for key, (module, chat) in sorted(
                chats.items(),
                key=lambda item: (item[1][0], item[1][1].name.casefold()),
            )
        ]
        return self.async_show_form(
            step_id="action_contacts",
            data_schema=vol.Schema(
                {
                    vol.Optional("contacts", default=saved): SelectSelector(
                        SelectSelectorConfig(
                            options=choices,
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )
