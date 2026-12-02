"""Generate an offline QR code containing the same URL programmed into NFC tags."""
import argparse
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='https://telephone.brulab.eu')
    parser.add_argument('--output',type=Path,default=Path('exhibition-qr.png'))
    args=parser.parse_args()
    try:
        import qrcode
    except ImportError:
        parser.error('Install exhibition/requirements-optional.txt first')
    qrcode.make(args.url).save(args.output)
    print('Saved QR code for '+args.url+' to '+str(args.output.resolve()))

if __name__=='__main__': main()
