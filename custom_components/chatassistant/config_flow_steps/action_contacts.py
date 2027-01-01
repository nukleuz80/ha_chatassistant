"""Options step: chats an administrator offers to automations (#771)."""

from __future__ import annotations

import asyncio
from dataclasses import replace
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
    # A malformed gateway response must not block removal of saved grants.
    errors: tuple[type[Exception], ...] = (
        *module_errors(module.key),
        AttributeError,
        TypeError,
        KeyError,
    )
    try:
        return await async_list_chats(module)
    except errors as err:
        _LOGGER.debug("Chats of %s unavailable (%s)", module.key, type(err).__name__)
        return []


class ActionContactsOptionsMixin(_OptionsBase):
    """Only chosen chats appear in the action editor, which every user can read."""

    _source_runtime: object = None
    _source_contacts: object = None
    _source_accounts: dict[str, str] | None = None
    _offered: dict[str, tuple[str, Chat]] | None = None

    def _accounts(self) -> dict[str, str]:
        """Snapshot identities before listing, and again before saving."""
        runtime = self._runtime_data()
        if runtime is None:
            return {}
        hub = runtime.messenger_hub
        return {
            key: hub.action_account(module)
            for key, module in hub.modules.items()
            if key in MESSENGERS
        }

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
        accounts = self._source_accounts or {}
        connected = [
            module
            for module in modules.values()
            if accounts.get(module.key) and module.status == STATUS_CONNECTED
        ]
        lists = await asyncio.gather(*(_list_contacts(m) for m in connected))
        for module, listed in zip(connected, lists, strict=True):
            if modules.get(module.key) is not module:
                return {}
            for chat in listed:
                key = f"{module.key}:{chat.chat_id}"
                account = accounts[module.key]
                if key not in chats or chats[key][1].account != account:
                    chats[key] = (module.key, replace(chat, account=account))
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
            self._source_accounts = self._accounts()
            self._offered = await self._action_chats()
        if (
            self._source_runtime is not self._runtime_data()
            or self._source_accounts != self._accounts()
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
                        chats[key][1].saved(chats[key][0])
                        for key in dict.fromkeys(keys)
                        if key in chats
                    ]
                }
            )
        saved = [
            f"{module}:{chat.chat_id}"
            for module, chat in chosen_contacts(self.config_entry.options)
            if chats[f"{module}:{chat.chat_id}"][1].account == chat.account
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
