from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .api import FIELDS
from . import DOMAIN
async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([MakerSensor(c,entry,key) for key in FIELDS])
class MakerSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    def __init__(self,c,entry,key):
        super().__init__(c)
        self.key = key
        self._attr_name = key.replace('_',' ').capitalize()
        self._attr_unique_id = f'{entry.entry_id}_{key}'
        self._attr_device_info = {'identifiers': {(DOMAIN,entry.entry_id)}, 'name':'MakerWorld Stats', 'manufacturer':'TheModSmith'}
        self._attr_state_class = 'measurement'
        if key == 'points': self._attr_native_unit_of_measurement = 'points'
    @property
    def native_value(self): return self.coordinator.data.get(self.key)
    @property
    def available(self): return super().available and self.native_value is not None
