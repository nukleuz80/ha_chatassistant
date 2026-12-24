"""Options flow steps for the areas each user may use."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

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

from ..access import AREAS
from ..const import CONF_USER_AREAS
from .common import _OptionsBase


class AccessOptionsMixin(_OptionsBase):
    """Options flow steps for the areas each user may use."""

    async def _restrictable_users(self) -> dict[str, str]:
        """Return people who sign in, without administrators."""
        return {
            user.id: user.name or user.id
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated and not user.is_admin
        }

    async def async_step_user_access(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the user."""
        users = await self._restrictable_users()
        if not users:
            return self.async_abort(reason="no_restrictable_users")
        if user_input is not None:
            self._read_form(user_input)
            if self._back:
                return self._menu("data_privacy")
            self._access_user_id = user_input["user"]
            return await self.async_step_user_areas()
        saved = self.config_entry.options.get(CONF_USER_AREAS) or {}
        choices: list[SelectOptionDict] = [
            {"value": user_id, "label": f"🔒 {name}" if user_id in saved else name}
            for user_id, name in sorted(
                users.items(), key=lambda item: item[1].casefold()
            )
        ]
        return self.async_show_form(
            step_id="user_access",
            data_schema=vol.Schema(
                {
                    vol.Required("user"): SelectSelector(
                        SelectSelectorConfig(options=choices)
                    )
                }
            ),
        )

    async def async_step_user_areas(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Restrict one user, or lift the restriction."""
        users = await self._restrictable_users()
        user_id = self._access_user_id
        if user_id not in users:
            return self.async_abort(reason="no_restrictable_users")
        saved = dict(self.config_entry.options.get(CONF_USER_AREAS) or {})
        if user_input is not None:
            self._read_form(user_input)
            # Forget deleted users. An inactive one keeps its restriction.
            known = {user.id for user in await self.hass.auth.async_get_users()}
            saved = {key: areas for key, areas in saved.items() if key in known}
            if user_input["restricted"]:
                # An empty list is a valid choice: nothing is allowed
                saved[user_id] = [
                    area for area in AREAS if area in user_input.get("areas", [])
                ]
            else:
                saved.pop(user_id, None)
            return self._save({CONF_USER_AREAS: saved})
        return self.async_show_form(
            step_id="user_areas",
            data_schema=vol.Schema(
                {
                    vol.Required("restricted", default=user_id in saved): bool,
                    vol.Optional(
                        "areas", default=saved.get(user_id, list(AREAS))
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=list(AREAS),
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                            translation_key="user_areas",
                        )
                    ),
                }
            ),
            description_placeholders={"user": users[user_id]},
        )
