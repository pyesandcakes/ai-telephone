#pragma once
#include <stdint.h>
#include <string.h>

// GAP authentication and GATT connection callbacks can arrive in either order.
// Call from BLE callbacks under the caller's lock, never interpret auth alone as
// a connection. Early authentication is bounded in time and matched to its peer.
class HidLinkState {
 public:
  void connect(const uint8_t address[6], uint32_t now) {
    connected_ = true;
    memcpy(peer_, address, 6);
    encrypted_ = pending_ && pendingSuccess_ &&
                 static_cast<uint32_t>(now - authenticatedAt_) <= 2000 &&
                 memcmp(pendingPeer_, address, 6) == 0;
    pending_ = false;
  }
  void authenticate(const uint8_t address[6], bool success, uint32_t now) {
    if (connected_) {
      if (memcmp(peer_, address, 6) == 0) encrypted_ = success;
    } else {
      memcpy(pendingPeer_, address, 6);
      authenticatedAt_ = now;
      pendingSuccess_ = success;
      pending_ = true;
    }
  }
  void disconnect() { connected_ = encrypted_ = pending_ = false; }
  bool connected() const { return connected_; }
  bool encrypted() const { return connected_ && encrypted_; }
 private:
  uint8_t peer_[6] = {}, pendingPeer_[6] = {};
  uint32_t authenticatedAt_ = 0;
  bool connected_ = false, encrypted_ = false, pending_ = false, pendingSuccess_ = false;
};
