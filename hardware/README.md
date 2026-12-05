# Hardware projects

Each device application lives in its own folder with its own PlatformIO config,
source, wiring instructions and tests. Open the device folder in PlatformIO.

- [AI Telephone Bluetooth button](ai-telephone-button/README.md): classic ESP32,
  battery-powered BLE keyboard; GPIO27-to-GND switch, Space key to display Mac.

The repository-root `platformio.ini` and `src/main.cpp` belong to the separate
LD2450 radar experiment. Building the button does not compile or change that sketch.
