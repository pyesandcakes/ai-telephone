#include <Arduino.h>
#include <atomic>
#include <BLEDevice.h>
#include <BLEHIDDevice.h>
#include <BLE2902.h>
#include <BLESecurity.h>
#include <esp_gap_ble_api.h>
#include "ButtonState.h"
#include "HidLinkState.h"
#include "DiagnosticSpace.h"

#ifndef BUTTON_PIN
#if CONFIG_IDF_TARGET_ESP32S3
#define BUTTON_PIN 3
#else
#define BUTTON_PIN 32
#endif
#endif
#ifndef STATUS_LED_PIN
#define STATUS_LED_PIN -1
#endif

#if CONFIG_IDF_TARGET_ESP32S3
static const char* deviceName = "AI Telephone Button S3";
#else
static const char* deviceName = "AI Telephone Button";
#endif

// Standard keyboard report: modifiers, reserved byte, six key usages.
// Output report accepts the host's keyboard LED state; it does not drive the button lamp.
static uint8_t reportMap[] = {
  0x05,0x01, 0x09,0x06, 0xA1,0x01, 0x85,0x01,
  0x05,0x07, 0x19,0xE0, 0x29,0xE7, 0x15,0x00, 0x25,0x01,
  0x75,0x01, 0x95,0x08, 0x81,0x02,
  0x95,0x01, 0x75,0x08, 0x81,0x01,
  0x95,0x05, 0x75,0x01, 0x05,0x08, 0x19,0x01, 0x29,0x05, 0x91,0x02,
  0x95,0x01, 0x75,0x03, 0x91,0x01,
  0x95,0x06, 0x75,0x08, 0x15,0x00, 0x25,0x65,
  0x05,0x07, 0x19,0x00, 0x29,0x65, 0x81,0x00, 0xC0
};

static std::atomic<bool> connected{false}, encrypted{false}, restartAdvertising{false};
static BLECharacteristic* keyboardInput;
static BLE2902* notificationGuard;
static ButtonState button;
static DiagnosticSpace diagnosticSpace;
static bool wasReady = false;
static esp_bd_addr_t peerAddress;
static std::atomic<bool> encryptionPending{false};
static uint32_t connectedAt = 0;
static HidLinkState linkState;
static portMUX_TYPE linkMux = portMUX_INITIALIZER_UNLOCKED;

static void sendSpace(bool down) {
  uint8_t report[8] = {};
  if (down) report[2] = 0x2C;  // USB HID Space usage, not ASCII.
  keyboardInput->setValue(report, sizeof(report));
  keyboardInput->notify();
  Serial.println(down ? "Space key down submitted." : "Space key up submitted.");
}

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer*, esp_ble_gatts_cb_param_t* param) override {
    const uint32_t now = millis();
    portENTER_CRITICAL(&linkMux);
    linkState.connect(param->connect.remote_bda, now);
    memcpy(peerAddress, param->connect.remote_bda, sizeof(peerAddress));
    connectedAt = now;
    encrypted.store(linkState.encrypted());
    connected.store(true);
    encryptionPending.store(!linkState.encrypted());
    portEXIT_CRITICAL(&linkMux);
    notificationGuard->setNotifications(encrypted.load());
    Serial.println(encrypted.load() ? "Bluetooth connected; retained earlier authentication for this peer." : "Bluetooth connected; waiting for encrypted HID link.");
    // Request a responsive link. The Mac decides the final interval.
    esp_ble_conn_update_params_t params = {};
    memcpy(params.bda, param->connect.remote_bda, sizeof(params.bda));
    params.min_int = 12;  // 15 ms in 1.25-ms units.
    params.max_int = 24;  // 30 ms.
    params.latency = 0;
    params.timeout = 400;  // 4 seconds in 10-ms units.
    esp_ble_gap_update_conn_params(&params);

  }
  void onDisconnect(BLEServer*) override {
    portENTER_CRITICAL(&linkMux);
    linkState.disconnect();
    connected.store(false);
    encryptionPending.store(false);
    encrypted.store(false);
    portEXIT_CRITICAL(&linkMux);
    notificationGuard->setNotifications(false);
    restartAdvertising.store(true);
  }
};

class SecurityCallbacks : public BLESecurityCallbacks {
  uint32_t onPassKeyRequest() override { return 0; }
  void onPassKeyNotify(uint32_t) override { }
  bool onConfirmPIN(uint32_t) override { return false; }  // No passkey UI on this device.
  bool onSecurityRequest() override { return true; }
  void onAuthenticationComplete(esp_ble_auth_cmpl_t result) override {
    Serial.printf("Authentication callback: success=%d reason=0x%02x connected=%d.\n", result.success, result.fail_reason, connected.load());
    portENTER_CRITICAL(&linkMux);
    linkState.authenticate(result.bd_addr, result.success, millis());
    encrypted.store(linkState.encrypted());
    const bool live = linkState.connected();
    portEXIT_CRITICAL(&linkMux);
    if (!live) {
      Serial.println("Authentication retained for the incoming connection callback.");
      return;
    }
    if (encrypted.load()) {
      // Arduino-ESP32 2.0.17 keeps a local CCCD flag that can be stale on a
      // bonded host reconnect. Enable its notify guard after encryption, as
      // ESP32-BLE-Keyboard does on connection. This is not a host delivery ACK.
      notificationGuard->setNotifications(true);
      Serial.println("BLE encryption established; local keyboard notification guard enabled.");
    } else {
      notificationGuard->setNotifications(false);
      Serial.printf("BLE authentication failed (reason 0x%02x). Forget the device and pair again.\n", result.fail_reason);
    }
  }
};

class SubscriptionCallbacks : public BLEDescriptorCallbacks {
  void onWrite(BLEDescriptor* descriptor) override {
    const auto value = descriptor->getValue();
    Serial.printf("Host wrote keyboard subscription: %s.\n", value[0] & 1 ? "enabled" : "disabled");
  }
};

class ReportCallbacks : public BLECharacteristicCallbacks {
  void onStatus(BLECharacteristic*, Status status, uint32_t code) override {
    if (status != Status::SUCCESS_NOTIFY)
      Serial.printf("Keyboard notification status=%d code=%u (not delivered).\n", static_cast<int>(status), code);
  }
};

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);  // Dry NO switch between GPIO and GND.
  if (STATUS_LED_PIN >= 0) pinMode(STATUS_LED_PIN, OUTPUT);
  BLEDevice::init(deviceName);
  BLEDevice::setEncryptionLevel(ESP_BLE_SEC_ENCRYPT_NO_MITM);
  BLEDevice::setSecurityCallbacks(new SecurityCallbacks());
  auto* server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());
  auto* hid = new BLEHIDDevice(server);
  hid->manufacturer()->setValue("AI Telephone");
  hid->hidInfo(0, 0x02);  // Normally connectable; no remote wake claim.
  keyboardInput = hid->inputReport(1);
  keyboardInput->setCallbacks(new ReportCallbacks());
  notificationGuard = static_cast<BLE2902*>(keyboardInput->getDescriptorByUUID(BLEUUID((uint16_t)0x2902)));
  // Permit HID discovery/CCCD writes before pairing completes. Actual key
  // report reads and writes remain encrypted, and sends require encryption.
  notificationGuard->setAccessPermissions(ESP_GATT_PERM_READ | ESP_GATT_PERM_WRITE);
  notificationGuard->setCallbacks(new SubscriptionCallbacks());
  keyboardInput->getDescriptorByUUID(BLEUUID((uint16_t)0x2908))->setAccessPermissions(ESP_GATT_PERM_READ);
  uint8_t released[8] = {};
  keyboardInput->setValue(released, sizeof(released));
  auto* keyboardOutput = hid->outputReport(1);
  keyboardOutput->getDescriptorByUUID(BLEUUID((uint16_t)0x2908))->setAccessPermissions(ESP_GATT_PERM_READ);
  hid->reportMap(reportMap, sizeof(reportMap));
  // Battery charge is not measured; leave the optional level value unset.
  BLESecurity security;
  security.setAuthenticationMode(ESP_LE_AUTH_BOND);
  security.setCapability(ESP_IO_CAP_NONE);
  security.setInitEncryptionKey(ESP_BLE_ENC_KEY_MASK | ESP_BLE_ID_KEY_MASK);
  security.setRespEncryptionKey(ESP_BLE_ENC_KEY_MASK | ESP_BLE_ID_KEY_MASK);
  hid->startServices();
  auto* advertising = BLEDevice::getAdvertising();
  advertising->setAppearance(0x03C1);  // HID keyboard.
  advertising->addServiceUUID(hid->hidService()->getUUID());
  advertising->setScanResponse(true);
  advertising->start();
  Serial.printf("%s: GPIO%d to GND; debounce 25 ms, cooldown 650 ms.\n", deviceName, BUTTON_PIN);
  Serial.println("Firmware: encrypted HID reconnect fix v2. Pair in Mac Bluetooth settings.");
  Serial.println("GPIO transitions and key submissions are logged. ? = status; TEST + Enter = delayed Space; PINTEST + Enter = input pull test.");
}

void loop() {
  if (restartAdvertising.exchange(false)) {
    BLEDevice::startAdvertising();
    Serial.println("Disconnected; advertising again. Presses are discarded.");
  }
  // The legacy library requests encryption before the server callback. Retry
  // once after the link settles so cached reconnects do not stall that request.
  if (connected.load() && encryptionPending.load() && millis() - connectedAt >= 150) {
    encryptionPending.store(false);
    const esp_err_t result = esp_ble_set_encryption(peerAddress, ESP_BLE_SEC_ENCRYPT);
    Serial.printf("Deferred link encryption request: %d.\n", result);
  }
  const bool ready = connected.load() && encrypted.load() && notificationGuard->getNotifications();
  if (ready != wasReady) {
    Serial.println(ready ? "Encrypted keyboard link ready; release button, then press after 750 ms." : "Keyboard link not ready; presses discarded.");
    if (ready) sendSpace(false);
  }
  wasReady = ready;
  const bool rawPressed = digitalRead(BUTTON_PIN) == LOW;
  static bool previousRaw = false;
  if (rawPressed != previousRaw) {
    previousRaw = rawPressed;
    Serial.printf("GPIO%d %s.\n", BUTTON_PIN, rawPressed ? "LOW (pressed)" : "HIGH (released)");
  }
  const uint32_t now = millis();
  static char command[8] = {};
  static uint8_t commandLength = 0;
  bool pinProbed = false;
  while (Serial.available()) {
    const char character = Serial.read();
    if (character == '?') {
      Serial.printf("Status: connected=%d encrypted=%d local_notify=%d GPIO%d=%s\n", connected.load(), encrypted.load(), notificationGuard->getNotifications(), BUTTON_PIN, rawPressed ? "LOW" : "HIGH");
    } else if (character == '\n' || character == '\r') {
      command[commandLength] = 0;
      if (strcmp(command,"TEST") == 0)
        Serial.println(diagnosticSpace.schedule(now,ready) ? "Diagnostic Space scheduled in 5 seconds. Focus TextEdit; do not press the button." : "Diagnostic rejected: link not ready or test already pending.");
      if (strcmp(command,"PINTEST") == 0) {
        // Explicit USB diagnostic only. Never drive the pin as an output.
        // Suppress physical edges and clear any key while changing weak pulls.
        diagnosticSpace.cancel();
        button.update(millis(),false,false);
        if (ready) sendSpace(false);
        pinMode(BUTTON_PIN,INPUT_PULLUP); delay(5);
        const int up = digitalRead(BUTTON_PIN);
        pinMode(BUTTON_PIN,INPUT_PULLDOWN); delay(5);
        const int down = digitalRead(BUTTON_PIN);
        pinMode(BUTTON_PIN,INPUT_PULLUP); delay(5);
        const int restored = digitalRead(BUTTON_PIN);
        Serial.printf("PINTEST GPIO%d: pullup=%d pulldown=%d restored=%d.\n",BUTTON_PIN,up,down,restored);
        pinProbed = true;
      }
      commandLength = 0;
    } else if (commandLength < sizeof(command)-1) command[commandLength++] = character;
    else commandLength = 0;
  }
  if (pinProbed) { delay(1); return; }
  const bool diagnosticPressed = diagnosticSpace.pressed(now,ready,rawPressed);
  static bool previousDiagnostic = false;
  if (diagnosticPressed != previousDiagnostic) {
    previousDiagnostic = diagnosticPressed;
    Serial.println(diagnosticPressed ? "Diagnostic virtual switch pressed (GPIO bypassed)." : "Diagnostic virtual switch released.");
  }
  switch (button.update(now, rawPressed || diagnosticPressed, ready)) {
    case ButtonState::SpaceDown: sendSpace(true); break;
    case ButtonState::SpaceUp: sendSpace(false); break;
    default: break;
  }
  if (STATUS_LED_PIN >= 0) digitalWrite(STATUS_LED_PIN, ready || (now / 500) % 2);
  delay(1);  // Yield to BLE; no reconnect sleeps or network requests in the press path.
}
