"""Phone pixel video, black and white variant: take the binary masks from
step 1, apply the same flicker fix and 3x3 closing, then pixelate each mask
to a small size and upscale it with nearest neighbor.

Run with the rembg venv python:
  ~/workspace/.venv-rembg/bin/python phone_bw.py \
      --masks <dir of m_f_*.png> --out <dir for p_f_*.png> \
      [--small 72x134] [--big 720x1340]

Assemble the video with ffmpeg, no audio track:
  ffmpeg -framerate 8 -i p_f_%04d.png -c:v libx264 -pix_fmt yuv420p out.mp4
"""
import argparse
import os
import json
import numpy as np
from PIL import Image
from scipy import ndimage


def parse_size(text):
    w, h = text.split('x')
    return int(w), int(h)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--masks', required=True, help='input dir with m_f_*.png')
    ap.add_argument('--out', required=True, help='output dir for p_f_*.png')
    ap.add_argument('--small', default='72x134', help='pixelated size WxH')
    ap.add_argument('--big', default='720x1340', help='upscaled size WxH')
    args = ap.parse_args()
    small_size = parse_size(args.small)
    big_size = parse_size(args.big)
    os.makedirs(args.out, exist_ok=True)

    names = sorted(f for f in os.listdir(args.masks)
                   if f.startswith('m_f_') and f.endswith('.png'))
    n = len(names)
    areas = np.array([int(np.array(Image.open(os.path.join(args.masks, f))).sum() // 255)
                      for f in names])
    print('frames:', n)

    def max_jump(a):
        d = np.abs(np.diff(a.astype(float)))
        base = np.maximum(a[:-1], a[1:]).astype(float)
        base[base == 0] = 1
        r = d / base
        return float(r.max()), int(np.argmax(r))

    mj_before, mj_before_idx = max_jump(areas)
    print(f'max adjacent jump BEFORE fix: {mj_before:.3f} at frames '
          f'{mj_before_idx}->{mj_before_idx + 1}')

    masks = {}
    for i, f in enumerate(names):
        masks[i] = np.array(Image.open(os.path.join(args.masks, f))) > 0

    areas2 = areas.copy()
    fixed = []
    for i in range(n):
        neigh = [areas2[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < n]
        med = float(np.median(neigh))
        if med > 0 and areas2[i] < 0.7 * med:
            j = i - 1
            while j >= 0 and j in fixed:
                j -= 1
            if j >= 0:
                masks[i] = masks[j].copy()
            else:
                k = i + 1
                while k < n and k in fixed:
                    k += 1
                masks[i] = masks[k].copy() if k < n else masks[i]
            areas2[i] = int(masks[i].sum())
            fixed.append(i)
            print(f'fixed frame {i} ({names[i]}): area {areas[i]} -> '
                  f'{areas2[i]} (neighbor median {med:.0f})')

    mj_after, mj_after_idx = max_jump(areas2)
    print(f'max adjacent jump AFTER fix: {mj_after:.3f} at frames '
          f'{mj_after_idx}->{mj_after_idx + 1}')
    print(f'fixed {len(fixed)} frames: {[names[i] for i in fixed]}')

    struct = np.ones((3, 3), dtype=bool)
    for i, f in enumerate(names):
        m = ndimage.binary_closing(masks[i], structure=struct)
        img = Image.fromarray((m.astype(np.uint8) * 255), 'L')
        small = img.resize(small_size, Image.LANCZOS)
        small = small.point(lambda v: 255 if v >= 128 else 0)
        big = small.resize(big_size, Image.NEAREST)
        big.save(os.path.join(args.out, 'p_' + f[2:]))
        if (i + 1) % 50 == 0:
            print(f'{i + 1}/{n} pixelated', flush=True)

    with open(os.path.join(args.out, 'phone_bw_report.json'), 'w') as fp:
        json.dump({
            'frames': n,
            'fixed_count': len(fixed),
            'fixed_frames': [names[i] for i in fixed],
            'fixed_indices': fixed,
            'max_jump_before': mj_before,
            'max_jump_before_idx': mj_before_idx,
            'max_jump_after': mj_after,
            'max_jump_after_idx': mj_after_idx,
        }, fp, indent=2)
    print('ALL DONE')
