# AI Telephone Bluetooth button — classic ESP32

Battery-powered Bluetooth LE keyboard for the photographed classic ESP32 development board.
The Mac receives one Space key press per button press. No Wi-Fi credentials, Cloudflare
request, browser Bluetooth permission or helper application is needed for the button.
Use the Mac's **local** exhibition display/client so it reveals a prepared cached image
before acknowledging the PC. A tunnel-hosted page still incurs its normal PC round trip.

## Wiring

Disconnect power while wiring. Connect the button's **normally open dry switch contacts**:

```text
ESP32 D27 (GPIO27) ───── button NO contact
ESP32 GND ───────────── button COM contact
```

The GPIO uses its internal 3.3 V pull-up; pressing connects it to ground. Do not feed
5 V into the GPIO. Illuminated buttons have separate lamp terminals: this firmware
uses only the switch contacts. The existing wires in the supplied photo could not be
traced reliably, so GPIO27 is a deliberate default, not a claim about their current wiring.
Change `BUTTON_PIN=27` in `platformio.ini` if using another suitable input pin.

Power the development board through its micro-USB port from the power bank. The cable
is for power only during the exhibition. Charge percentage is not measured or invented.

## Upload once

This is a **separate PlatformIO project**. It does not edit the existing radar project
at the repository root. Flashing this onto an ESP replaces whatever firmware is currently
on that physical board; it does not combine radar and button functionality.

1. Open this `ble-button` folder in VS Code with PlatformIO (not the repository root).
2. Connect the ESP to your computer with a data-capable USB cable.
3. Click PlatformIO **Upload**. If it stays at `Connecting...`, hold the board's BOOT
   button until writing starts, then release it.
4. Open Serial Monitor at 115200 baud if you want connection messages.
5. Disconnect from the computer and reconnect the micro-USB power cable to the power bank.

Command-line equivalent from this folder:

```sh
pio run
pio run --target upload
```

The project pins Espressif32 6.12.0 / Arduino-ESP32 2.0.17 and uses its built-in BLE
library. No third-party keyboard library is required. Target: `esp32dev`, 4 MiB flash,
`huge_app.csv` partition layout (no OTA). This is not firmware for ESP8266, S2 or S3.

## Pair with the display Mac

1. Power on the ESP. In macOS System Settings → Bluetooth, connect to
   **AI Telephone Button**. Pair only with the Mac that drives the HDMI screens.
2. If Keyboard Setup Assistant opens, close it; this single-key device cannot type
   the identification keys it requests. Check that the device remains connected.
3. Open and click the **local** AI Telephone display page. Put it in full screen.
4. Press the physical button. It behaves like pressing Space on your keyboard.

The ESP stores Bluetooth bonds and advertises again after disconnecting. The Mac
must reconnect to the paired device; automatic reconnection behaviour needs checking
on the actual Mac. If it does not reconnect, select it in Bluetooth settings. A firmware
change that alters its HID identity may require forgetting it and pairing again.

Keep the display page focused. Space goes to whichever app is focused; this firmware
cannot enforce browser focus. It also cannot tell whether an image is prepared or shown.

## Press behaviour and delay

- 25 ms stable-input debounce.
- 35 ms key-down pulse followed by an explicit key-up; holding never repeats.
- 650 ms minimum between sent presses, matching the current exhibition lockout.
- Presses during the lockout or disconnection are discarded, never queued.
- On connection, clear any stale key, allow 750 ms to settle and require a released
  button before accepting a new press. Holding through startup/reconnection cannot advance.
- Request a 15–30 ms BLE connection interval with no slave latency. The Mac chooses
  the actual interval; these settings are not an end-to-end latency measurement.
- No deep sleep, Wi-Fi, long polling, model calls or intentional reconnect sleeps.

An optional active-high indicator LED can be enabled by setting `STATUS_LED_PIN` to
an otherwise unused output pin (use an appropriate series resistor). Default is `-1`,
disabled, because the exact board LED/wiring is unconfirmed. It blinks while waiting
and stays on while a host has connected and enabled keyboard notifications. It does
**not** confirm browser focus, image readiness or successful display.

If the power bank shuts off, use its low-current/always-on mode if available. Battery
capacity alone cannot predict runtime without measuring this board and power bank.

## Validation

Compiled successfully for ESP32 using PlatformIO. Host C++ tests cover switch bounce,
explicit key release, held presses, spam/cooldown, disconnected presses, reconnect-held,
boot-held and the `millis()` counter wrapping. Run them with:

```sh
c++ -std=c++11 -I include tests/button_state_test.cpp -o /tmp/button-test
/tmp/button-test
```

Physical flashing, macOS pairing/reconnection, range and button-to-screen latency have
not been tested yet. First test one press, holding, fast tapping, power cycling and
moving to the intended distance with a prepared visitor turn. The app should advance
only when its next frame is ready and must not play back ignored presses later.
