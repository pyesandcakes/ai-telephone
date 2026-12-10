#include <cassert>
#include <iostream>
#include "HidLinkState.h"
int main() {
  const uint8_t mac[6] = {1,2,3,4,5,6}, other[6] = {7,8,9,10,11,12};
  HidLinkState early;
  early.authenticate(mac,true,100); assert(!early.connected() && !early.encrypted());
  early.connect(mac,101); assert(early.connected() && early.encrypted());
  early.disconnect(); assert(!early.connected() && !early.encrypted());
  early.connect(mac,200); assert(!early.encrypted()); // No stale replay after disconnect.
  early.authenticate(mac,true,201); assert(early.encrypted());
  early.authenticate(other,false,202); assert(early.encrypted()); // Other peer cannot overwrite link.
  early.authenticate(mac,false,203); assert(!early.encrypted());
  HidLinkState wrong;
  wrong.authenticate(mac,true,10);wrong.connect(other,20);assert(!wrong.encrypted());
  HidLinkState old;
  old.authenticate(mac,true,10);old.connect(mac,2011);assert(!old.encrypted());
  HidLinkState failed;
  failed.authenticate(mac,false,10);failed.connect(mac,11);assert(!failed.encrypted());
  HidLinkState wrap;
  wrap.authenticate(mac,true,UINT32_MAX-10);wrap.connect(mac,5);assert(wrap.encrypted());
  std::cout << "Passed: both callback orders, peer matching, stale/failed auth, disconnect and rollover\n";
}
