from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .api import FIELDS, GIFT_CARD_FIELDS
from . import DOMAIN
async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([MakerSensor(c,entry,key) for key in (*FIELDS, *GIFT_CARD_FIELDS)])
class MakerSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    def __init__(self,c,entry,key):
        super().__init__(c)
        self.key = key
        self._attr_name = ('Tracked gift cards' if key == 'gift_cards_redeemed'
                           else key.replace('_',' ').capitalize())
        self._attr_unique_id = f'{entry.entry_id}_{key}'
        self._attr_device_info = {'identifiers': {(DOMAIN,entry.entry_id)}, 'name':'MakerWorld Stats', 'manufacturer':'TheModSmith'}
        self._attr_state_class = 'measurement'
        if key == 'points': self._attr_native_unit_of_measurement = 'points'
        if key == 'gift_card_balance':
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_state_class = None
            self._attr_suggested_display_precision = 2
            self._attr_icon = 'mdi:wallet-giftcard'
    @property
    def native_unit_of_measurement(self):
        if self.key == 'gift_card_balance':
            return self.coordinator.data.get('gift_card_currency')
        return super().native_unit_of_measurement
    @property
    def native_value(self): return self.coordinator.data.get(self.key)
    @property
    def available(self): return super().available and self.native_value is not None
