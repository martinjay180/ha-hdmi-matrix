"""Local 8×8 HDMI matrix integration."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import config_validation as cv

from .api import MatrixClient
from .const import (
    DOMAIN, CONF_POLL_INTERVAL, CONF_STATE_INDEX, CONF_MIXED_BULK,
    DEFAULT_POLL_INTERVAL, DEFAULT_STATE_INDEX, DEFAULT_MIXED_BULK,
)
from .coordinator import MatrixCoordinator
from .services import async_setup_services

PLATFORMS = [Platform.SELECT]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register integration actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    settings = {**entry.data, **entry.options}
    client = MatrixClient(
        async_get_clientsession(hass), settings[CONF_HOST],
        settings.get(CONF_STATE_INDEX, DEFAULT_STATE_INDEX),
        settings.get(CONF_MIXED_BULK, DEFAULT_MIXED_BULK),
    )
    coordinator = MatrixCoordinator(
        hass, entry, client, settings.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)
    )
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
