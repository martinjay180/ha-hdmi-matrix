"""Device-scoped bulk routing action."""
import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import DOMAIN, SERVICE_ROUTE

ROUTE_SCHEMA = vol.Schema({
    vol.Required("device_id"): cv.string,
    vol.Required("routing"): vol.All(cv.string, vol.Match(r"^[1-8]{8}\Z")),
})


@callback
def async_setup_services(hass: HomeAssistant):
    """Register integration-wide action once."""
    async def route_all(call: ServiceCall):
        device = dr.async_get(hass).async_get(call.data["device_id"])
        entries = hass.data.get(DOMAIN, {})
        if device is None:
            raise HomeAssistantError("HDMI matrix device not found")
        matches = [entries[eid] for eid in device.config_entries if eid in entries]
        if len(matches) != 1:
            raise HomeAssistantError("Select a single loaded HDMI matrix device")
        await matches[0].async_route_all(call.data["routing"])

    hass.services.async_register(DOMAIN, SERVICE_ROUTE, route_all, schema=ROUTE_SCHEMA)
