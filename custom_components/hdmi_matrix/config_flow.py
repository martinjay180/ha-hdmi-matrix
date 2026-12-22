"""UI setup and options, without writing to the matrix during setup."""
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MatrixClient, MatrixError, normalize_host
from .const import (
    DOMAIN, CONF_POLL_INTERVAL, CONF_STATE_INDEX, CONF_MIXED_BULK,
    DEFAULT_POLL_INTERVAL, DEFAULT_STATE_INDEX, DEFAULT_MIXED_BULK,
    input_names, output_names,
)


def connection_schema(values):
    return {
        vol.Required(CONF_HOST, default=values.get(CONF_HOST, "")): str,
        vol.Required(CONF_POLL_INTERVAL, default=values.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)):
            vol.All(vol.Coerce(int), vol.Range(min=5, max=3600)),
        vol.Required(CONF_STATE_INDEX, default=values.get(CONF_STATE_INDEX, DEFAULT_STATE_INDEX)):
            vol.All(vol.Coerce(int), vol.In([0, 1])),
        vol.Required(CONF_MIXED_BULK, default=values.get(CONF_MIXED_BULK, DEFAULT_MIXED_BULK)): bool,
    }


def clean_settings(values):
    values = dict(values)
    values[CONF_HOST] = normalize_host(values[CONF_HOST])
    for prefix in ("input", "output"):
        for i in range(1, 9):
            key = f"{prefix}_{i}"
            if key in values:
                values[key] = values[key].strip()
                if not values[key]:
                    raise ValueError("Names cannot be blank")
    if len(set(x.casefold() for x in input_names(values))) != 8:
        raise ValueError("Input names must be distinct")
    if len(set(x.casefold() for x in output_names(values))) != 8:
        raise ValueError("Output names must be distinct")
    return values


async def probe(hass, values):
    client = MatrixClient(async_get_clientsession(hass), values[CONF_HOST], values[CONF_STATE_INDEX])
    return await client.get_state()


class MatrixConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                cleaned = clean_settings(user_input)
                cleaned[CONF_NAME] = cleaned[CONF_NAME].strip()
                if not cleaned[CONF_NAME]:
                    raise ValueError
                state = await probe(self.hass, cleaned)
            except ValueError:
                errors["base"] = "invalid_settings"
            except MatrixError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(state.mac)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=cleaned[CONF_NAME], data=cleaned)
        values = user_input or {}
        schema = {
            vol.Required(CONF_NAME, default=values.get(CONF_NAME, "HDMI Matrix")): str,
            **connection_schema(values),
        }
        return self.async_show_form(step_id="user", data_schema=vol.Schema(schema), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return MatrixOptionsFlow()


class MatrixOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        values = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            values.update(user_input)
            try:
                cleaned = clean_settings(user_input)
                state = await probe(self.hass, cleaned)
                if state.mac != self.config_entry.unique_id:
                    errors["base"] = "different_device"
                else:
                    return self.async_create_entry(title="", data=cleaned)
            except ValueError:
                errors["base"] = "invalid_settings"
            except MatrixError:
                errors["base"] = "cannot_connect"
        schema = connection_schema(values)
        for prefix, names in (("input", input_names(values)), ("output", output_names(values))):
            for i, name in enumerate(names, 1):
                schema[vol.Required(f"{prefix}_{i}", default=name)] = str
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema), errors=errors)
