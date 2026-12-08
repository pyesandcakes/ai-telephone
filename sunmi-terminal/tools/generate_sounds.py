#!/usr/bin/env python3
"""Original DEBRIS terminal sounds, deterministic standard-library synthesis.
Run from anywhere: python3 sunmi-terminal/tools/generate_sounds.py
No samples, third-party DSP, runtime generation, downloads, or external assets.
"""
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import struct
import wave

ROOT = Path(__file__).resolve().parents[1]
RATE = 44100
TAU = 2*math.pi


def voice(t, frequency, duration):
    if not 0 <= t < duration:
        return 0.0
    # Rounded pulse/sine hybrid, restrained odd harmonics, subtle analogue drift.
    attack = min(1.0, t/0.004)
    release = min(1.0, (duration-t)/0.014)
    envelope = math.sin(attack*math.pi/2)**2 * math.sin(release*math.pi/2)**2
    envelope *= 0.70+0.30*math.exp(-t/0.036)
    phase = TAU*frequency*t + 0.012*math.sin(TAU*5.2*t)
    return envelope*(math.sin(phase)+0.16*math.sin(3*phase)+0.035*math.sin(5*phase))/1.195


def tones(duration, notes):
    samples = [0.0]*round(RATE*duration)
    for start, length, frequency, gain in notes:
        for i in range(round(start*RATE), min(len(samples),round((start+length)*RATE))):
            samples[i] += gain*voice(i/RATE-start, frequency, length)
    return samples


def click():
    randomizer = random.Random(4043)
    samples = []
    previous_noise = 0.0
    for i in range(round(RATE*0.044)):
        t = i/RATE
        noise = randomizer.uniform(-1,1)
        high_noise = noise-previous_noise
        previous_noise = noise
        attack = min(1.0,t/0.0015)
        end = min(1.0,(0.044-t)/0.006)
        # Two damped resonances give a small metal actuator, not a notification.
        resonant = 0.66*math.sin(TAU*1180*t)+0.24*math.sin(TAU*2065*t)
        samples.append(attack*end*(resonant*math.exp(-t/0.007)+0.12*high_noise*math.exp(-t/0.003)))
    return samples


def write(name, samples, peak, description):
    # Remove tiny DC offsets and preserve headroom; mono 16-bit PCM for API 25.
    mean = sum(samples)/len(samples)
    samples = [value-mean for value in samples]
    scale = peak/max(abs(value) for value in samples)
    samples = [value*scale for value in samples]
    # Endpoints at zero to avoid DAC switching ticks.
    samples[0] = samples[-1] = 0.0
    path = ROOT/'audio'/f'{name}.wav'
    with wave.open(str(path),'wb') as output:
        output.setparams((1,2,RATE,len(samples),'NONE','not compressed'))
        output.writeframes(struct.pack('<'+'h'*len(samples),*(round(value*32767) for value in samples)))
    shutil.copyfile(path,ROOT/'app/src/main/res/raw'/path.name)
    return {'file':path.name,'duration_ms':round(len(samples)/RATE*1000),
            'sample_rate':RATE,'channels':1,'bits':16,'peak_dbfs':round(20*math.log10(peak),2),
            'rms_dbfs':round(20*math.log10(math.sqrt(sum(v*v for v in samples)/len(samples))),2),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'design':description}


def main():
    (ROOT/'audio').mkdir(exist_ok=True)
    (ROOT/'app/src/main/res/raw').mkdir(parents=True,exist_ok=True)
    manifest = [
        write('session_retrieved',tones(0.224,[(0,0.091,740,0.85),(0.108,0.110,988,0.86)]),0.50,
              '740 -> 988 Hz, two gated rounded-pulse voices, dry 17 ms separation.'),
        write('image_selected',click(),0.36,
              'Seeded noise excitation with damped 1180/2065 Hz actuator resonances; no reverb.'),
        write('printing_complete',tones(0.516,[(0,0.118,740,0.80),(0.145,0.118,988,0.78),(0.290,0.218,880,0.90)]),0.52,
              '740 -> 988 -> 880 Hz, restrained rise then settled final tone; no major-triad fanfare.'),
    ]
    (ROOT/'audio/manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for item in manifest:
        print(item['file'],str(item['duration_ms'])+' ms',str(item['peak_dbfs'])+' dBFS')


if __name__ == '__main__':
    main()
