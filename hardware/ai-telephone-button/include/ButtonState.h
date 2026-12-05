#pragma once
#include <stdint.h>

// Pure state machine: disconnected, held and too-fast presses are never queued.
class ButtonState {
 public:
  enum Event { None, SpaceDown, SpaceUp };
  static constexpr uint32_t DebounceMs = 25;
  static constexpr uint32_t CooldownMs = 650;
  static constexpr uint32_t PulseMs = 35;
  static constexpr uint32_t ConnectSettleMs = 750;

  Event update(uint32_t now, bool rawPressed, bool linkReady) {
    if (!initialised_) {
      initialised_ = true;
      raw_ = stable_ = rawPressed;
      changedAt_ = now;
    }
    if (rawPressed != raw_) {
      raw_ = rawPressed;
      changedAt_ = now;
    }
    bool edge = false;
    if (stable_ != raw_ && elapsed(now, changedAt_) >= DebounceMs) {
      stable_ = raw_;
      edge = true;
    }
    if (!linkReady) {
      connected_ = false;
      armed_ = keyDown_ = false;
      return None;
    }
    if (!connected_) {
      connected_ = true;
      connectedAt_ = now;
      armed_ = keyDown_ = false;
      return None;
    }
    if (elapsed(now, connectedAt_) < ConnectSettleMs) return None;
    if (!stable_ && !raw_) armed_ = true;
    if (keyDown_ && elapsed(now, pressedAt_) >= PulseMs) {
      keyDown_ = false;
      return SpaceUp;
    }
    if (edge && stable_) {
      const bool send = armed_ && !keyDown_ &&
                        (!hasSent_ || elapsed(now, pressedAt_) >= CooldownMs);
      armed_ = false;  // A rejected press must be released, not replayed later.
      if (send) {
        hasSent_ = keyDown_ = true;
        pressedAt_ = now;
        return SpaceDown;
      }
    }
    return None;
  }

 private:
  static uint32_t elapsed(uint32_t now, uint32_t then) { return now - then; }
  bool initialised_ = false, raw_ = false, stable_ = false;
  bool connected_ = false, armed_ = false, keyDown_ = false, hasSent_ = false;
  uint32_t changedAt_ = 0, connectedAt_ = 0, pressedAt_ = 0;
};
