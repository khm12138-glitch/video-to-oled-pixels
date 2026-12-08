"""Step 3: verify a frames.h by decoding sample frames back to images.

Checks every frame is exactly 1024 bytes, checks the count matches
FRAME_COUNT, and writes upscaled sample PNGs for a visual check.

Run with the rembg venv python (or any python with Pillow and numpy):
  ~/workspace/.venv-rembg/bin/python step3_verify.py \
      --frames-h <path to frames.h> --out <preview dir> \
      [--samples 0,40,100,150,200,250,290]
"""
import argparse
import os
import re
import numpy as np
from PIL import Image


def decode_frame(buf):
    img = np.zeros((128, 64), dtype=np.uint8)
    for y in range(128):
        for x in range(64):
            if (buf[y * 8 + x // 8] >> (x % 8)) & 1:
                img[y, x] = 255
    return img


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames-h', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--samples', default='0,40,100,150,200,250,290')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    text = open(args.frames_h).read()
    m = re.search(r'FRAME_COUNT\s*=\s*(\d+)', text)
    if not m:
        raise SystemExit('FRAME_COUNT not found in frames.h')
    count = int(m.group(1))
    hexes = re.findall(r'0x([0-9A-Fa-f]{2})', text)
    total = len(hexes)
    print(f'FRAME_COUNT = {count}, bytes found = {total}')
    if total != count * 1024:
        raise SystemExit(f'byte count mismatch: expected {count * 1024}, '
                         f'found {total}')
    print('every frame is exactly 1024 bytes: OK')

    data = bytes(int(h, 16) for h in hexes)
    samples = [int(s) for s in args.samples.split(',') if s.strip() != '']
    samples = sorted({s for s in samples if 0 <= s < count})
    for i in samples:
        img = decode_frame(data[i * 1024:(i + 1) * 1024])
        Image.fromarray(img, 'L').resize((256, 512), Image.NEAREST).save(
            os.path.join(args.out, f'vf_{i:04d}.png'))
        print(f'sample frame {i}: white pixels = {int((img > 0).sum())}')
    print(f'wrote {len(samples)} sample images to {args.out}')
    print('ALL DONE')
