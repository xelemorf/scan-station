#!/usr/bin/env python3
"""PNM -> PNG (PIL, compress_level 1: ~7.6 s for 300dpi colour vs ~20 s scanimage zlib)."""
import sys
from PIL import Image

def main():
    if len(sys.argv) != 3:
        print("usage: pnm2png.py in.pnm out.png", file=sys.stderr); return 2
    Image.open(sys.argv[1]).save(sys.argv[2], compress_level=1)
    return 0

if __name__ == "__main__":
    sys.exit(main())
