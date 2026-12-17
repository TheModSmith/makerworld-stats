# MakerWorld Stats

A custom Home Assistant integration for monitoring MakerWorld creator statistics directly within Home Assistant.

Developed by **TheModSmith**.

## Features

- MakerWorld points balance
- Total downloads
- Total likes
- Collections
- Followers
- Boosts received
- Available boost tokens
- Automatic gift card discovery, remaining balance, unspent count and tracked count (optional)
- Automatic hourly updates
- Independent of the Bambu Lab printer integration

## Installation via HACS

1. Open HACS in Home Assistant.
2. Add this repository as a custom repository using the Integration category.
3. Download MakerWorld Stats.
4. Restart Home Assistant.
5. Navigate to Settings → Devices & Services → Add Integration.
6. Search for MakerWorld Stats and sign in.

## Manual Installation

1. Download this repository.
2. Copy the integration files from the repository root into `custom_components/makerworld` in your Home Assistant configuration directory.
3. Restart Home Assistant and add the integration.

## Credits

Based on [Omarchy MakerWorld](https://github.com/dreed47/omarchy-makerworld).

## Disclaimer

This is an unofficial integration and is not affiliated with MakerWorld or Bambu Lab. It uses an unofficial API that may change without notice.

## Licence

MIT

## Automatic gift card tracking (optional)

Open Settings → Devices & services → MakerWorld Stats → Configure. Enable **automatic gift card tracking** and submit. This discovers existing and newly redeemed gift cards every hourly refresh using the existing MakerWorld login. No manual references or currency selection are required. You can also refresh using `homeassistant.update_entity` on a MakerWorld Stats sensor.

After upgrading from v0.1.4, explicitly enable the new option: previous manual tracking does not automatically grant permission to download redemption history. Saving the new options removes the legacy references and currency from the active configuration (old backups may still contain them). Existing sensor unique IDs are unchanged. Disable the option at any time to stop gift card requests.

### Privacy and limitations

- MakerWorld's read-only redemption history API may include spendable gift card codes. When tracking is enabled, these responses temporarily enter Home Assistant's memory. The integration extracts only redemption references and currency, and does not intentionally persist, log, expose or forward gift card codes. References are used only for read-only balance requests to MakerWorld. Only aggregate statistics enter the coordinator and sensor states. Python cannot guarantee secure memory erasure; external debugging, network inspection or memory dumps are outside this guarantee.
- Tracking is disabled by default. No redemption history or balance requests are made while disabled.
- Currency is detected from redemption history and checked against the status response. A combined balance is unavailable when currencies differ or there are no cards with a known currency. Counts remain available for valid empty or mixed-currency histories. If a history or balance request fails, gift card sensors are unavailable rather than showing misleading partial totals; other creator statistics continue to update.
- These are unofficial API endpoints and response schemas; they may change. The status response schema was observed in a browser capture; the history parser follows the earlier integration's expected schema and requires live validation.
