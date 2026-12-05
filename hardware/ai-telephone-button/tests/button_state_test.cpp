#include <cassert>
#include <cstdint>
#include <iostream>
#include "ButtonState.h"
using E = ButtonState;
static void connect(E& b, uint32_t base=0) {
  assert(b.update(base,false,true)==E::None);
  assert(b.update(base+750,false,true)==E::None);
}
int main() {
  E b; connect(b);
  assert(b.update(800,true,true)==E::None);
  assert(b.update(810,false,true)==E::None);
  assert(b.update(815,true,true)==E::None);
  assert(b.update(839,true,true)==E::None);
  assert(b.update(840,true,true)==E::SpaceDown);
  assert(b.update(874,true,true)==E::None);
  assert(b.update(875,true,true)==E::SpaceUp);
  assert(b.update(9000,true,true)==E::None); // Holding never repeats.
  b.update(9010,false,true); b.update(9035,false,true);
  b.update(9040,true,true); assert(b.update(9065,true,true)==E::SpaceDown);
  b.update(9100,true,true); b.update(9110,false,true); b.update(9135,false,true);
  b.update(9140,true,true); assert(b.update(9165,true,true)==E::None); // Spam ignored.
  assert(b.update(10000,true,true)==E::None); // No delayed replay.
  b.update(10010,false,true); b.update(10035,false,true);
  b.update(10040,true,true); assert(b.update(10065,true,true)==E::SpaceDown);
  b.update(10070,true,false); // Disconnect during a pulse.
  b.update(11000,true,true); assert(b.update(12000,true,true)==E::None);
  b.update(12010,false,true); b.update(12035,false,true);
  b.update(12040,true,true); assert(b.update(12065,true,true)==E::SpaceDown);
  E held; held.update(0,true,true); assert(held.update(2000,true,true)==E::None);
  held.update(2010,false,true); held.update(2035,false,true);
  held.update(2040,true,true); assert(held.update(2065,true,true)==E::SpaceDown);
  E off; off.update(0,false,false);off.update(10,true,false);off.update(40,true,false);
  off.update(50,false,false);off.update(80,false,false);connect(off,100);
  assert(off.update(1000,false,true)==E::None);
  E wrap;const uint32_t base=UINT32_MAX-900;connect(wrap,base);
  wrap.update(base+800,true,true);assert(wrap.update(base+825,true,true)==E::SpaceDown);
  assert(wrap.update(base+860,true,true)==E::SpaceUp);
  wrap.update(base+870,false,true);wrap.update(base+895,false,true);
  wrap.update(base+1500,true,true);assert(wrap.update(base+1525,true,true)==E::SpaceDown);
  std::cout << "Passed: bounce, key release, hold, spam, cooldown, offline/reconnect, boot-held and millis rollover\n";
}
