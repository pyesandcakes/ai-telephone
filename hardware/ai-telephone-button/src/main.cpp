#include <Arduino.h>
#include <atomic>
#include <BLEDevice.h>
#include <BLEHIDDevice.h>
#include <BLE2902.h>
#include <BLESecurity.h>
#include <esp_gap_ble_api.h>
#include "ButtonState.h"

#ifndef BUTTON_PIN
#define BUTTON_PIN 27
#endif
#ifndef STATUS_LED_PIN
#define STATUS_LED_PIN -1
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

static std::atomic<bool> connected{false}, restartAdvertising{false};
static BLECharacteristic* keyboardInput;
static ButtonState button;
static bool wasReady = false;

static void sendSpace(bool down) {
  uint8_t report[8] = {};
  if (down) report[2] = 0x2C;  // USB HID Space usage, not ASCII.
  keyboardInput->setValue(report, sizeof(report));
  keyboardInput->notify();
}

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer*, esp_ble_gatts_cb_param_t* param) override {
    connected.store(true);
    // Request a responsive link. The Mac decides the final interval.
    esp_ble_conn_update_params_t params = {};
    memcpy(params.bda, param->connect.remote_bda, sizeof(params.bda));
    params.min_int = 12;  // 15 ms in 1.25-ms units.
    params.max_int = 24;  // 30 ms.
    params.latency = 0;
    params.timeout = 400;  // 4 seconds in 10-ms units.
    esp_ble_gap_update_conn_params(&params);
    Serial.println("Bluetooth link connected; waiting for keyboard subscription.");
  }
  void onDisconnect(BLEServer*) override {
    connected.store(false);
    restartAdvertising.store(true);
  }
};

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);  // Dry NO switch between GPIO and GND.
  if (STATUS_LED_PIN >= 0) pinMode(STATUS_LED_PIN, OUTPUT);
  BLEDevice::init("AI Telephone Button");
  BLEDevice::setEncryptionLevel(ESP_BLE_SEC_ENCRYPT_NO_MITM);
  auto* server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());
  auto* hid = new BLEHIDDevice(server);
  hid->manufacturer()->setValue("AI Telephone");
  hid->hidInfo(0, 0x02);  // Normally connectable; no remote wake claim.
  keyboardInput = hid->inputReport(1);
  uint8_t released[8] = {};
  keyboardInput->setValue(released, sizeof(released));
  hid->outputReport(1);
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
  Serial.printf("AI Telephone Button: GPIO%d to GND; debounce 25 ms, cooldown 650 ms.\n", BUTTON_PIN);
  Serial.println("Pair in Mac Bluetooth settings, then focus the local exhibition page.");
}

void loop() {
  if (restartAdvertising.exchange(false)) {
    BLEDevice::startAdvertising();
    Serial.println("Disconnected; advertising again. Presses are discarded.");
  }
  auto* subscription = static_cast<BLE2902*>(keyboardInput->getDescriptorByUUID(BLEUUID((uint16_t)0x2902)));
  const bool ready = connected.load() && subscription && subscription->getNotifications();
  if (ready && !wasReady) sendSpace(false);  // Clear a stale key before new presses.
  wasReady = ready;
  const uint32_t now = millis();
  switch (button.update(now, digitalRead(BUTTON_PIN) == LOW, ready)) {
    case ButtonState::SpaceDown: sendSpace(true); break;
    case ButtonState::SpaceUp: sendSpace(false); break;
    default: break;
  }
  if (STATUS_LED_PIN >= 0) digitalWrite(STATUS_LED_PIN, ready || (now / 500) % 2);
  delay(1);  // Yield to BLE; no reconnect sleeps or network requests in the press path.
}
