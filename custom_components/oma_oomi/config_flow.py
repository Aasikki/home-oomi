"""Config flow for OmaOomi integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import CannotConnect, InvalidAuth, OmaOomiApiClient
from .const import CONF_CONTRACT_ID, CONF_METERING_POINT, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

STEP_REAUTH_CONFIRM_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


class OmaOomiConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for OmaOomi."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._username = ""
        self._password = ""
        self._metering_points: dict[str, dict[str, str]] = {}
        self._reauth_entry: ConfigEntry | None = None

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication for a config entry."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        assert self._reauth_entry is not None
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate the new password and update the config entry."""
        assert self._reauth_entry is not None
        errors: dict[str, str] = {}

        if user_input is not None:
            client = OmaOomiApiClient(
                username=self._reauth_entry.data[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )

            try:
                await client.async_login()
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception during reauthentication")
                errors["base"] = "unknown"
            finally:
                await client.close()

            if not errors:
                return self.async_update_reload_and_abort(
                    self._reauth_entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_CONFIRM_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "username": self._reauth_entry.data[CONF_USERNAME]
            },
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Log in and fetch the electricity contracts on the account."""
        errors: dict[str, str] = {}

        if user_input is not None:
            client = OmaOomiApiClient(
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )

            try:
                await client.async_login()
                metering_points = await client.async_get_metering_points()
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception during setup")
                errors["base"] = "unknown"
            else:
                if not metering_points:
                    errors["base"] = "no_metering_points"
            finally:
                await client.close()

            if not errors:
                self._username = user_input[CONF_USERNAME]
                self._password = user_input[CONF_PASSWORD]
                self._metering_points = metering_points
                return await self.async_step_metering_point()

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_metering_point(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick one of the metering points on the account."""
        if user_input is not None:
            gsrn = user_input[CONF_METERING_POINT]
            contract = self._metering_points[gsrn]
            await self.async_set_unique_id(gsrn)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"OmaOomi ({contract['label']})",
                data={
                    CONF_USERNAME: self._username,
                    CONF_PASSWORD: self._password,
                    CONF_METERING_POINT: gsrn,
                    CONF_CONTRACT_ID: contract["id"],
                },
            )

        options = [
            SelectOptionDict(value=gsrn, label=info["label"])
            for gsrn, info in self._metering_points.items()
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_METERING_POINT): SelectSelector(
                    SelectSelectorConfig(
                        options=options, mode=SelectSelectorMode.DROPDOWN
                    )
                ),
            }
        )
        return self.async_show_form(step_id="metering_point", data_schema=schema)
