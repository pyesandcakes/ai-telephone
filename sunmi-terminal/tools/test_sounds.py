#!/usr/bin/env python3
"""Asset delivery checks using the Python standard library only."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]

class SoundAssets(unittest.TestCase):
    def test_wave_format_bounds_and_bundled_bytes(self):
        limits = {'session_retrieved.wav':(180,250),'image_selected.wav':(30,60),'printing_complete.wav':(400,600)}
        for item in json.loads((ROOT/'audio/manifest.json').read_text()):
            with self.subTest(asset=item['file']):
                path = ROOT/'audio'/item['file']
                with wave.open(str(path),'rb') as wav:
                    self.assertEqual((wav.getnchannels(),wav.getsampwidth(),wav.getframerate()),(1,2,44100))
                    duration = wav.getnframes()/wav.getframerate()*1000
                    self.assertTrue(limits[item['file']][0]<=duration<=limits[item['file']][1])
                    samples = struct.unpack('<'+'h'*wav.getnframes(),wav.readframes(wav.getnframes()))
                self.assertEqual(samples[0],0);self.assertEqual(samples[-1],0)
                self.assertLess(max(abs(v) for v in samples),20000) # intentional headroom, no clipped PCM
                self.assertLess(abs(sum(samples)/len(samples)),2)
                self.assertEqual(path.read_bytes(),(ROOT/'app/src/main/res/raw'/item['file']).read_bytes())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),item['sha256'])

    def test_originals_regenerate_identically(self):
        paths = list((ROOT/'audio').glob('*.wav'))+[ROOT/'audio/manifest.json']
        original = {p:p.read_bytes() for p in paths}
        subprocess.run([sys.executable,str(ROOT/'tools/generate_sounds.py')],check=True,capture_output=True)
        for path, data in original.items():self.assertEqual(path.read_bytes(),data)

if __name__ == '__main__':unittest.main()
