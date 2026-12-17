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
- Remaining balance, unspent count and tracked count for manually registered gift cards (optional)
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
2. Copy the `custom_components/makerworld` folder into your Home Assistant `custom_components` directory.
3. Restart Home Assistant and add the integration.

## Credits

Based on [Omarchy MakerWorld](https://github.com/dreed47/omarchy-makerworld).

## Disclaimer

This is an unofficial integration and is not affiliated with MakerWorld or Bambu Lab. It uses an unofficial API that may change without notice.

## Licence

MIT

## Gift card privacy

Gift card tracking is disabled by default. Open the integration's options to enter only the `PR-` redemption references (not the checkout codes) and select a currency. Find each reference in the `redeemNo` parameter of a Check Status request in the browser's Network panel. All references must belong to the same region and currency; a shared currency symbol alone cannot distinguish regions. Add newly redeemed cards manually. Remove all references to disable tracking.

The integration never requests redemption history, which includes spendable gift card codes. It calls only MakerWorld's read-only status endpoint using the existing login token and the supplied references. Only the aggregate balance, currency and counts enter the coordinator and sensor states. References are saved in integration options; do not share those or credentials publicly. Unexpected status response schemas are rejected without logging response bodies. This behavior is based on the observed API response; the server could change its response in the future.
