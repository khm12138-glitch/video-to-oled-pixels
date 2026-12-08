"""Step 1: subtitle repaint, rembg u2net matting, vertical continuity filter,
warm color cleanup. Outputs binary masks (white is the person, black is the
background) plus mask_areas.json.

Run with the rembg venv python:
  ~/workspace/.venv-rembg/bin/python step1_extract_masks.py \
      --frames <dir of f_*.png> --out <masks dir> \
      [--band 520:605] [--offset 25]

The subtitle band defaults match a 720x1340 phone recording. Measure the
band from a probe frame for any other source and pass it with --band.
"""
import argparse
import io
import os
import glob
import json
import numpy as np
from multiprocessing import Pool
from rembg import remove, new_session
from PIL import Image

BAND = (520, 605)
OFFSET = 25


def make_session():
    return new_session('u2net')


def repaint(arr):
    y0, y1 = BAND
    band = arr[y0:y1, :, :]
    r, g, b = band[..., 0], band[..., 1], band[..., 2]
    s = r + g + b
    m_yellow = (r > 110) & (g > 80) & ((r - b) > 35) & ((g - b) > 15)
    m_glow = (s > 480) & (np.abs(r - b) < 50) & (np.abs(g - b) < 50)
    m_gray = (s > 150) & (np.abs(r - b) < 15) & (np.abs(g - b) < 15)
    m = m_yellow | m_glow | m_gray
    band[m] = (0, 0, 0)
    arr[y0:y1, :, :] = band
    return arr


def process(path):
    out_dir, _ = OUT
    name = os.path.basename(path)
    outp = os.path.join(out_dir, 'm_' + name)
    if os.path.exists(outp):
        return name, int(np.array(Image.open(outp)).sum() // 255)
    session = make_session()
    img = Image.open(path).convert('RGB')
    arr = np.array(img).astype(np.int16)
    arr = repaint(arr)
    buf = io.BytesIO()
    Image.fromarray(arr.astype(np.uint8)).save(buf, format='PNG')
    rgba = Image.open(io.BytesIO(remove(buf.getvalue(), session=session))).convert('RGBA')
    a = np.array(rgba)
    y0, y1 = BAND
    alpha = a[..., 3] > 128
    orig = alpha.copy()
    for y in range(y0, y1):
        keep = orig[y - OFFSET, :] & orig[y + OFFSET, :]
        alpha[y, :] &= keep
    a[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
    out = Image.fromarray(a, 'RGBA')
    bg = Image.new('RGBA', out.size, (0, 0, 0, 255))
    comp = np.array(Image.alpha_composite(bg, out).convert('RGB')).astype(np.int16)
    band = comp[y0:y1, :, :]
    r, g, b = band[..., 0], band[..., 1], band[..., 2]
    s = r + g + b
    mask = (s > 50) & ((r - b) > 12)
    sub = alpha[y0:y1, :]
    sub[mask] = False
    Image.fromarray((alpha.astype(np.uint8) * 255), 'L').save(outp)
    return name, int(alpha.sum())


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', required=True, help='input dir with f_*.png')
    ap.add_argument('--out', required=True, help='output dir for m_*.png masks')
    ap.add_argument('--band', default='520:605', help='subtitle band y0:y1')
    ap.add_argument('--offset', type=int, default=25,
                    help='continuity check distance in px')
    args = ap.parse_args()
    y0, y1 = (int(v) for v in args.band.split(':'))
    BAND = (y0, y1)
    OFFSET = args.offset
    OUT = (args.out, None)
    os.makedirs(args.out, exist_ok=True)
    files = sorted(glob.glob(os.path.join(args.frames, 'f_*.png')))
    print('total frames:', len(files), flush=True)
    areas = {}
    with Pool(4) as pool:
        for i, (name, area) in enumerate(pool.imap_unordered(process, files, chunksize=4)):
            areas[name] = area
            if (i + 1) % 20 == 0:
                print(f'{i + 1}/{len(files)} done, last: {name}', flush=True)
    with open(os.path.join(os.path.dirname(args.out.rstrip('/')), 'mask_areas.json'), 'w') as f:
        json.dump(areas, f, sort_keys=True)
    print('ALL DONE, areas saved')
