"""Shared polling and verified routing operations."""
from datetime import timedelta
import asyncio
import logging

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import MatrixClient, MatrixError, MatrixState
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class MatrixCoordinator(DataUpdateCoordinator[MatrixState]):
    def __init__(self, hass, entry, client: MatrixClient, interval: int):
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry,
            update_interval=timedelta(seconds=interval), always_update=False,
        )
        self.client = client
        self._operation_lock = asyncio.Lock()

    async def _async_update_data(self):
        try:
            return await self.client.get_state()
        except MatrixError as exc:
            raise UpdateFailed(str(exc)) from exc

    async def _command(self, operation, *args):
        async with self._operation_lock:
            try:
                state = await operation(*args)
            except MatrixError as exc:
                # A failed request or sequential bulk operation may have
                # partially succeeded. Reflect the real state, not a guess.
                await self.async_refresh()
                raise HomeAssistantError(str(exc)) from exc
            self.async_set_updated_data(state)

    async def async_set_input(self, output, source):
        await self._command(self.client.set_input, output, source)

    async def async_route_all(self, routing):
        await self._command(self.client.route_all, routing)
