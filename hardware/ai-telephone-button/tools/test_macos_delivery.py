"""macOS-only diagnostic: opens a scratch TextEdit doc, probes the input, then
commands exactly one Bluetooth Space. Requires this project's TEST/PINTEST firmware
and pyserial (available in PlatformIO). Does not read existing TextEdit documents.
Run: python tools/test_macos_delivery.py /dev/cu.usbserial-0001
"""
import serial,time,subprocess,json,sys
from pathlib import Path

def apple(script,*args):
 return subprocess.check_output(['osascript','-e',script,*args],text=True).removesuffix('\n')

trace=[]
if len(sys.argv)!=2:raise SystemExit('Usage: python tools/test_macos_delivery.py /dev/cu.YOUR_ESP_PORT')
with serial.Serial(sys.argv[1],115200,timeout=.2) as port:
 port.dtr=False;port.rts=False
 ready=False;deadline=time.monotonic()+25
 while time.monotonic()<deadline:
  line=port.readline().decode(errors='replace').strip()
  if line:trace.append(line);print(line,flush=True)
  if 'Encrypted keyboard link ready' in line:ready=True;break
 if not ready:raise RuntimeError('No confirmed ready link; diagnostic was not sent')
 time.sleep(1)
 name=apple('tell application "TextEdit"\nset d to make new document\nactivate\nreturn name of d\nend tell')
 if apple('tell application "TextEdit" to get frontmost')!='true':raise RuntimeError('TextEdit not focused; diagnostic not sent')
 port.write(b'PINTEST\n')
 deadline=time.monotonic()+1
 probe=''
 while time.monotonic()<deadline:
  line=port.readline().decode(errors='replace').strip()
  if line:trace.append(line);print(line,flush=True)
  if line.startswith('PINTEST '):probe=line
 script='on run argv\ntell application "TextEdit"\nreturn text of document (item 1 of argv)\nend tell\nend run'
 probe_text=apple(script,name)
 port.write(b'TEST\n')
 deadline=time.monotonic()+8
 while time.monotonic()<deadline:
  line=port.readline().decode(errors='replace').strip()
  if line:trace.append(line);print(line,flush=True)
 script='on run argv\ntell application "TextEdit"\nreturn text of document (item 1 of argv)\nend tell\nend run'
 value=apple(script,name)
 result={'ready':ready,'pin_probe':probe,'probe_did_not_type':probe_text=='','test_document_length':len(value),'exactly_one_space':value==' ',
         'space_down_submitted':any('Space key down submitted' in x for x in trace),
         'notification_errors':[x for x in trace if 'not delivered' in x]}
 print('MACOS DELIVERY RESULT:',json.dumps(result),flush=True)
 Path('/private/tmp/telephone-keyboard-delivery-result.json').write_text(json.dumps(result,indent=2)+'\n')
 if value in ('',' '):
  apple('on run argv\ntell application "TextEdit" to close document (item 1 of argv) saving no\nend run',name)
