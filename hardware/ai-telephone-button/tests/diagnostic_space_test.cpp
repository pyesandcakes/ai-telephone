#include <cassert>
#include <iostream>
#include "DiagnosticSpace.h"
#include "ButtonState.h"
int main() {
  DiagnosticSpace test;
  assert(!test.schedule(0,false));assert(!test.pressed(6000,true,false));
  assert(test.schedule(100,true));assert(!test.schedule(200,true));
  assert(!test.pressed(5099,true,false));assert(test.pressed(5100,true,false));
  assert(test.pressed(5199,true,false));assert(!test.pressed(5200,true,false));
  assert(!test.pressed(10000,true,false));
  assert(test.schedule(10000,true));assert(!test.pressed(11000,false,false));assert(!test.pressed(16000,true,false));
  assert(test.schedule(20000,true));assert(!test.pressed(25000,true,true));assert(!test.pressed(26000,true,false));
  assert(test.schedule(30000,true));test.cancel();assert(!test.pressed(36000,true,false));
  DiagnosticSpace integrated;ButtonState button;int down=0,up=0;
  button.update(0,false,true);button.update(800,false,true);assert(integrated.schedule(1000,true));
  for(uint32_t t=1001;t<6300;t++) {
    auto event=button.update(t,integrated.pressed(t,true,false),true);
    if(event==ButtonState::SpaceDown)down++;
    if(event==ButtonState::SpaceUp)up++;
  }
  assert(down==1 && up==1);
  std::cout << "Passed: explicit TEST only, five-second delay, cancellation, no replay, one balanced Space\n";
}
