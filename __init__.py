from datetime import timedelta
import logging
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed
from .api import Client, AuthError, ApiError
DOMAIN = 'makerworld'
class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, logging.getLogger(__name__), name=DOMAIN, update_interval=timedelta(hours=1))
        self.entry = entry
        self.client = Client(async_get_clientsession(hass))
    async def _async_update_data(self):
        try:
            token = self.entry.data['access_token']
            try:
                data = await self.client.profile(token)
            except AuthError:
                t = await self.client.refresh(self.entry.data)
                self.hass.config_entries.async_update_entry(self.entry, data={**self.entry.data, **t})
                token = t['access_token']
                data = await self.client.profile(token)
            try:
                data.update(await self.client.gift_cards(
                    token, self.entry.options.get('gift_card_references', ''),
                    self.entry.options.get('gift_card_currency', 'GBP')
                ))
            except (ApiError, aiohttp.ClientError, TimeoutError):
                # Do not log response bodies, redemption IDs, or gift card codes.
                self.logger.debug('MakerWorld gift card statistics unavailable')
            return data
        except AuthError as exc: raise ConfigEntryAuthFailed('MakerWorld login expired') from exc
        except (ApiError, aiohttp.ClientError, TimeoutError) as exc: raise UpdateFailed('MakerWorld request failed') from exc
async def async_setup_entry(hass, entry):
    c = Coordinator(hass, entry)
    await c.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN,{})[entry.entry_id] = c
    await hass.config_entries.async_forward_entry_setups(entry,['sensor'])
    return True
async def async_unload_entry(hass, entry):
    ok = await hass.config_entries.async_unload_platforms(entry,['sensor'])
    if ok: hass.data[DOMAIN].pop(entry.entry_id,None)
    return ok
