"""Eight physical output selectors."""
from homeassistant.components.select import SelectEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, input_names, output_names

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    settings = {**entry.data, **entry.options}
    sources = input_names(settings)
    destinations = output_names(settings)
    async_add_entities([
        MatrixOutput(coordinator, entry, i, sources, destinations[i - 1])
        for i in range(1, 9)
    ])


class MatrixOutput(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:video-input-hdmi"

    def __init__(self, coordinator, entry, output, sources, name):
        super().__init__(coordinator)
        self.output = output
        self._attr_name = name
        self._attr_options = list(sources)
        self._attr_unique_id = f"{entry.unique_id}_output_{output}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.title,
            model=coordinator.data.model,
            configuration_url=coordinator.client.origin,
        )

    @property
    def current_option(self):
        if self.coordinator.data is None:
            return None
        return self.options[self.coordinator.data.routes[self.output - 1] - 1]

    async def async_select_option(self, option: str):
        if option not in self.options:
            raise HomeAssistantError("Unknown HDMI input")
        await self.coordinator.async_set_input(self.output, self.options.index(option) + 1)
