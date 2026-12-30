"""The OmaOomi integration."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import CannotConnect, InvalidAuth, OmaOomiApiClient
from .const import CONF_CONTRACT_ID, CONF_METERING_POINT, DOMAIN, SIGNAL_UPDATED
from .stats import async_import_hourly, load_state, statistic_metadata

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]
SCAN_INTERVAL = timedelta(minutes=15)
STORAGE_VERSION = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up OmaOomi from a config entry."""
    client = OmaOomiApiClient(
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        contract_id=entry.data.get(CONF_CONTRACT_ID) or None,
    )

    try:
        await client.async_login()
    except InvalidAuth as err:
        await client.close()
        raise ConfigEntryAuthFailed from err
    except CannotConnect as err:
        await client.close()
        raise ConfigEntryNotReady from err

    mp = entry.data[CONF_METERING_POINT]
    store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    state = load_state(await store.async_load() or {})
    energy_meta, cost_meta = statistic_metadata(mp)

    async def async_update(now: datetime, *, setup: bool = False) -> None:
        """Import new hourly rows into energy and cost statistics."""
        try:
            await async_import_hourly(
                hass, client, store, energy_meta, cost_meta, state, now
            )
        except InvalidAuth as err:
            if setup:
                raise
            _LOGGER.warning("OmaOomi update failed, will retry: %s", err)
            entry.async_start_reauth(hass)
            return
        except CannotConnect as err:
            if setup:
                raise
            _LOGGER.warning("OmaOomi update failed, will retry: %s", err)
            return
        async_dispatcher_send(hass, SIGNAL_UPDATED, entry.entry_id)

    try:
        await async_update(dt_util.now(), setup=True)
    except InvalidAuth as err:
        await client.close()
        raise ConfigEntryAuthFailed from err
    except CannotConnect as err:
        await client.close()
        raise ConfigEntryNotReady from err

    unsub = async_track_time_interval(hass, async_update, SCAN_INTERVAL)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "client": client,
        "state": state,
        "unsub": unsub,
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        data = hass.data[DOMAIN].pop(entry.entry_id)
        data["unsub"]()
        await data["client"].close()
    return unload_ok
