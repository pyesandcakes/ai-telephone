#pragma once
#include <stdint.h>

// Explicit USB-only TEST command, never run automatically at boot/reconnection.
// Supplies a synthetic switch edge through the normal debounce/key-up path.
class DiagnosticSpace {
 public:
  void cancel() { queued_ = active_ = false; }
  bool schedule(uint32_t now, bool ready) {
    if (!ready || queued_ || active_) return false;
    queued_ = true; scheduled_ = now; return true;
  }
  bool pressed(uint32_t now, bool ready, bool physicalPressed) {
    if (!ready) { queued_ = active_ = false; return false; }
    if (queued_ && static_cast<uint32_t>(now-scheduled_) >= 5000) {
      queued_ = false;
      if (!physicalPressed) { active_ = true; started_ = now; }
    }
    if (active_ && static_cast<uint32_t>(now-started_) >= 100) active_ = false;
    return active_;
  }
 private:
  bool queued_ = false, active_ = false;
  uint32_t scheduled_ = 0, started_ = 0;
};
