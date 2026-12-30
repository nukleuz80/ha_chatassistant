"""Options step: chats an administrator offers to automations (#771)."""

from __future__ import annotations

import asyncio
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

from .. import config_flow as _cf
from ..const import CONF_ACTION_CONTACTS, STATUS_CONNECTED
from ..messenger.base import MessengerModule
from ..messenger_action import (
    MESSENGERS,
    Chat,
    async_list_chats,
    chosen_contacts,
    module_errors,
)
from .common import _OptionsBase

_LOGGER = logging.getLogger(__name__)


async def _list_contacts(module: MessengerModule) -> list[Chat]:
    """One unavailable messenger must not hide the other accounts."""
    try:
        return await async_list_chats(module)
    except module_errors(module.key) as err:
        _LOGGER.debug("Chats of %s unavailable (%s)", module.key, type(err).__name__)
        return []


class ActionContactsOptionsMixin(_OptionsBase):
    """Only chosen chats appear in the action editor, which every user can read."""

    _source_runtime: object = None
    _source_contacts: object = None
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
        connected = [
            module
            for module in modules.values()
            if module.key in MESSENGERS and module.status == STATUS_CONNECTED
        ]
        lists = await asyncio.gather(*(_list_contacts(m) for m in connected))
        for module, listed in zip(connected, lists, strict=True):
            if modules.get(module.key) is not module:
                return {}
            for chat in listed:
                chats.setdefault(f"{module.key}:{chat.chat_id}", (module.key, chat))
        return chats

    async def async_step_action_contacts(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Choose the chats automations may pick from a list."""
        if not _cf.is_admin_request():
            return self.async_abort(reason="action_contacts_admin_only")
        if user_input is None:
            self._source_runtime = self._runtime_data()
            self._source_contacts = self.config_entry.options.get(CONF_ACTION_CONTACTS)
            self._offered = await self._action_chats()
        if (
            self._source_runtime is not self._runtime_data()
            or self._source_contacts
            != self.config_entry.options.get(CONF_ACTION_CONTACTS)
        ):
            return self.async_abort(reason="action_contacts_changed")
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
                        for key in dict.fromkeys(keys)
                        if key in chats
                    ]
                }
            )
        saved = [
            f"{module}:{chat.chat_id}"
            for module, chat in chosen_contacts(self.config_entry.options)
        ]
        choices: list[SelectOptionDict] = [
            chat.option(module)
            for module, chat in sorted(
                chats.values(),
                key=lambda item: (item[0], item[1].name.casefold()),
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
