#!/usr/bin/env python3
"""binarize.py — adaptive threshold a grayscale scan into true 1-bit B/W.

Usage: binarize.py <gray-in.png> <bw-out.png> [ratio]

Threshold = local paper background * ratio (default 0.85).

The background estimate is computed on a 1/8 downscale: first a MaxFilter
(dilate) removes the dark ink so the estimate is paper, not ink, then a
BoxBlur smooths it.  Without the MaxFilter a dense table (lots of digits and
rules) drags the blurred 'background' down -> the threshold falls -> thin
digits get erased / turn to blobs.  That was the unreadable table numbers
on page 3 of the 17:43 multipage scan.
"""
import sys
from PIL import Image, ImageFilter, ImageChops


def main():
    src, dst = sys.argv[1], sys.argv[2]
    ratio = float(sys.argv[3]) if len(sys.argv) > 3 else 0.85
    im = Image.open(src).convert('L')
    w, h = im.size
    # local paper-background estimate: downscale -> dilate ink away -> blur -> upscale
    small = im.resize((max(1, w // 8), max(1, h // 8)), Image.BILINEAR)
    bg = small.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.BoxBlur(6))
    bg = bg.resize((w, h), Image.BILINEAR)
    thresh = bg.point(lambda v: int(v * ratio))
    diff = ImageChops.subtract(im, thresh)   # > 0 where the pixel is lighter than threshold
    out = diff.point(lambda v: 255 if v > 0 else 0)
    out = out.convert('1', dither=Image.Dither.NONE)
    out.save(dst, optimize=True)


if __name__ == '__main__':
    main()
