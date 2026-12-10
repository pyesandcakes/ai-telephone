# AI Telephone Bluetooth button — ESP32 / ESP32-S3

Bluetooth LE keyboard for the original classic ESP32 and the current ESP32-S3 WROOM board.
The Mac receives one Space key press per button press. No Wi-Fi credentials, Cloudflare
request, browser Bluetooth permission or helper application is needed for the button.
Use the Mac's **local** exhibition display/client so it reveals a prepared cached image
before acknowledging the PC. A tunnel-hosted page still incurs its normal PC round trip.

## Current board targets

| Board | PlatformIO environment | Button wiring | Bluetooth name |
| --- | --- | --- | --- |
| Current ESP32-S3 WROOM | `esp32s3-button` (default) | GPIO3 to GND | AI Telephone Button S3 |
| Original classic ESP32 | `esp32dev` | GPIO32 to GND | AI Telephone Button |

The connected S3 was identified over USB as ESP32-S3 revision 0.2 with 16 MB quad
flash and 8 MB embedded PSRAM. The BLE build leaves PSRAM disabled because it is
not needed. The existing partition layout uses the first 4 MB; the flash header
is configured for the detected 16 MB. The CH34x UART bridge carries Serial at
115200 baud; native USB CDC is disabled for this board connection.

GPIO3 is a strapping pin on ESP32-S3. Leave the external button released during
power-up, reset and flashing. No eFuses are changed. See [Espressif's GPIO guide](https://docs.espressif.com/projects/esp-idf/en/v5.1/esp32s3/api-reference/peripherals/gpio.html).

## Wiring

Disconnect power while wiring. For the current S3, connect the button's
**normally open dry switch contacts**:

```text
ESP32-S3 GPIO3 ───── button NO contact
ESP32-S3 GND ─────── button COM contact
```

Use the header pin labelled 3/GPIO3, not the third physical pin. The input uses
its internal 3.3 V pull-up; pressing connects it to ground. Do not feed 5 V into
the input. Illuminated buttons have separate lamp terminals; this firmware uses
only the switch contacts. The old classic board's mapping remains GPIO32-to-GND
in its separate build environment. Change the selected environment's BUTTON_PIN
only if changing that physical board's wiring.

Power the board through its USB port from the computer while testing, then the
power bank during the exhibition. Charge percentage is not measured or invented.

## Upload once

This is a **separate PlatformIO project**. It does not edit the existing radar project
at the repository root. Flashing this onto an ESP replaces whatever firmware is currently
on that physical board; it does not combine radar and button functionality.

1. Open this `ai-telephone-button` folder in VS Code with PlatformIO (not the repository root).
2. Connect the ESP to your computer with a data-capable USB cable.
3. Click PlatformIO **Upload**. If it stays at `Connecting...`, hold the board's BOOT
   button until writing starts, then release it.
4. Open Serial Monitor at 115200 baud if you want connection messages.
5. Disconnect from the computer and reconnect the micro-USB power cable to the power bank.

Command-line equivalent from this folder:

```sh
pio run -e esp32s3-button
pio run -e esp32s3-button --target upload
```

The project pins Espressif32 6.12.0 / Arduino-ESP32 2.0.17 and uses its built-in BLE
library. No third-party keyboard library is required. Use `-e esp32dev` only for
the original classic board (4 MiB flash/GPIO32). Both use `huge_app.csv` without
OTA. ESP8266 and ESP32-S2 are not supported. Never flash one chip target's binary
onto the other chip.

## Pair with the display Mac

1. Power on the ESP. In macOS System Settings → Bluetooth, connect to
   **AI Telephone Button S3** for the current S3 (or **AI Telephone Button** for
   the classic board). Pair only with the Mac that drives the HDMI screens.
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
and stays on while the link is encrypted and the local notification guard is enabled. It does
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

The original build was compile-tested; see the connection fix below for the current hardware-validation status. Range and button-to-screen latency still need testing. First test one press, holding, fast tapping, power cycling and
moving to the intended distance with a prepared visitor turn. The app should advance
only when its next frame is ready and must not play back ignored presses later.

## Encrypted keyboard connection fix

The pinned Arduino-ESP32 2.0.17 BLE library creates encrypted HID report-reference
and CCCD descriptors, and its `notify()` checks a local `BLE2902` flag before
sending anything. A connected Mac can therefore fail HID discovery or reconnect
with that software flag disabled. A Bluetooth link alone does not prove a usable
keyboard, and `waiting for subscription` was not enough diagnostic information.

The firmware now makes report references readable and CCCD configuration writable
before authentication, while retaining encrypted key reports. The configured
BLEDevice encryption level requests encryption, with one deferred request after
150 ms for legacy reconnect timing; security callbacks track success
or print the failure reason. After successful authentication, the firmware enables
the local notification guard, following the Bluedroid compatibility pattern used
by ESP32-BLE-Keyboard. Disconnection clears both encryption and the software flag.
An explicit subsequent host unsubscribe is respected. No Space is generated until
the encrypted link settles and the switch has been released.

The local guard is not a host subscription acknowledgement or proof of delivery.
Use TextEdit to confirm actual input: type `A`, press the button, then type `B`;
expect `A B`. Serial output reports encryption, host CCCD writes, GPIO27 transitions,
key-down/up submissions and notification errors. Send `?` at 115200 baud for the
current status. A notify-success return means submission to the BLE stack, not
that the focused application consumed the key.

If authentication reports a stale-bond failure, forget **AI Telephone Button** in
Mac Bluetooth settings and pair it again. The firmware does not automatically erase
stored bonds. GPIO27-to-GND, 25 ms debounce, 35 ms pulse, 650 ms cooldown and the
750 ms connection-settle/release requirement are unchanged.

References:
- [Pinned BLE HID descriptor implementation](https://github.com/espressif/arduino-esp32/blob/2.0.17/libraries/BLE/src/BLEHIDDevice.cpp)
- [ESP32-BLE-Keyboard reconnect notification guard](https://github.com/T-vK/ESP32-BLE-Keyboard/blob/master/BleKeyboard.cpp)

### Hardware checks on 2026-12-10

Built and flashed over CP2102 USB on the connected classic ESP32. Host ButtonState
checks passed unchanged. macOS lists `AI Telephone Button` as a BLE HID keyboard.
A first revision exposed the encryption stall; the final flashed revision adds the
single deferred encryption request. Its live trace now confirms:

```text
Deferred link encryption request: 0.
Authentication callback: success=1 reason=0x00 connected=1.
BLE encryption established; local keyboard notification guard enabled.
Host wrote keyboard subscription: enabled.
Status: connected=1 encrypted=1 local_notify=1 GPIO27=HIGH
```

A successful end-to-end physical button/TextEdit test is still awaiting user
confirmation. Do not equate encryption or a submitted notification with a consumed
Space key. The diagnostic serial monitor was temporarily closed for flashing;
PlatformIO Serial Monitor can be reopened at 115200 baud after testing.

### Callback-order regression fix

A later serial capture caught authentication succeeding while `connected=0`, before
the GATT connection callback. Discarding that result and clearing encryption on
connect left the application waiting forever despite a secured HID link. The
`HidLinkState` helper now retains a recent authentication result for the matching
peer, handles either callback order, clears it on disconnect and expires stale
pre-connect results. Its callback-owned state is protected by a critical section;
only atomic flags are read by the button loop. Peer identity values are not logged.

Regression test:

```sh
c++ -std=c++11 -I include tests/hid_link_state_test.cpp -o /tmp/hid-link-test
/tmp/hid-link-test
```

Tests cover both callback orders, wrong peers, failed/expired authentication,
disconnect/reconnect and timer rollover. The final callback-order build compiled
and was flashed successfully. During the preceding hardware capture, neither
three reported switch presses nor a reported GPIO27-to-GND jumper test produced
a GPIO27 LOW transition. Physical wiring/pin identification remains unverified;
this is not evidence that the final end-to-end keyboard test passed.

## USB diagnostic commands

At 115200 baud, `?` prints status. `TEST` followed by Enter explicitly schedules
one synthetic switch press after five seconds, through the normal debounce and
key-down/up path; no test is scheduled at boot. It is cancelled on link loss or
if the physical input is held at the trigger time. Focus an empty test document
before using it. It does not change wiring or send arbitrary text.

`PINTEST` followed by Enter samples the configured GPIO with weak pull-up, weak
pull-down and restored pull-up, five milliseconds apart. The pin is never driven
as an output. It suppresses switch events during the probe and reinstates the
connection settle/release requirement afterward. These tiny delays occur only
when this explicit USB diagnostic is requested, not in normal button operation.

The [macOS delivery tool](tools/test_macos_delivery.py) creates its own empty
TextEdit document, checks that the pin probe typed nothing, sends the explicit
Space test, reads only that scratch document and closes it only if empty or one
Space. Run with the PlatformIO Python interpreter or a Python with pyserial:

```sh
python tools/test_macos_delivery.py /dev/cu.usbserial-0001
```

Live results on 2026-12-10: GPIO27 pull-up=1, pull-down=0, restored=1; the probe
produced no text; the synthetic switch produced exactly one real Space in TextEdit
with no BLE notification errors. This verifies the actual macOS report-delivery
path independently of the physical switch. A successful physical switch test is
still required. The wiring was not changed during these diagnostics.

The subsequent held-switch polarity capture produced 74 identical samples:
`pullup=1 pulldown=0 restored=1`, including the reported held interval. The test did
not detect either active-high or active-low drive from the physical switch at
GPIO27. Repeated probing was stopped and normal pull-up operation restored.
The next diagnostic is a user-confirmed alternate input/header contact (GPIO32)
or a voltage/continuity measurement; do not silently change the production pin
mapping while the signal wire is still on GPIO27.

### Current input mapping

On 2026-12-10, after the GPIO27 tests above, the user moved the signal wire to
GPIO32 while keeping ground unchanged. The current PlatformIO definition and
source fallback are therefore **GPIO32 to GND**. Earlier GPIO27 logs are historical
measurements, not the current wiring instructions. Physical validation on GPIO32
is recorded separately below when available.

GPIO32 follow-up: the user confirmed moving the signal wire, this mapping was
built/flashed, and the reported two-second physical press produced no GPIO32 LOW
transition in the capture. The user then pressed onboard EN/RESET and a second
boot appeared in the same USB trace, confirming the board identity. A fresh direct
GPIO32-to-board-GND contact or multimeter measurement remains outstanding; no
end-to-end physical-switch success is claimed. The independent Bluetooth Space
and GPIO27 pull-probe tests above passed. Current signal wiring remains GPIO32.

### ESP32-S3 migration — 2026-12-10

The user connected the new S3 and confirmed GPIO3-to-GND wiring. A separate
`esp32s3-button` environment was compiled; all host state-machine tests passed.
The S3 uses the same authentication-order fix, report format, debounce, cooldown
and explicit USB diagnostics. The old board environment and GPIO32 mapping remain
available. Pairing and physical GPIO3 validation are recorded when observed.

S3 hardware validation completed: firmware flashed using the S3 bootloader at
0x0000 and the detected 16 MB flash header. The Mac paired with **AI Telephone
Button S3**. Serial confirmed successful authentication, host subscription and
two physical GPIO3 LOW/HIGH cycles, each with a Space down/up submission. The user
confirmed real spaces arrived in TextEdit. This is a physical-switch success,
not the synthetic TEST command. Full-range and battery endurance tests remain
separate. Current production/test board: S3, button GPIO3 to GND.
