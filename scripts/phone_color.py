"""Phone pixel video, color variant: subtitle repaint, rembg u2net matting,
vertical continuity filter, composite on black, warm color cleanup, then
pixelate the color picture to a small size and upscale it with nearest
neighbor.

Run with the rembg venv python:
  ~/workspace/.venv-rembg/bin/python phone_color.py \
      --frames <dir of f_*.png> --out <dir for p_f_*.png> \
      [--band 520:605] [--offset 25] [--small 72x134] [--big 720x1340]

The subtitle band defaults match a 720x1340 phone recording. Measure the
band from a probe frame for any other source and pass it with --band.

Assemble the video with ffmpeg, no audio track:
  ffmpeg -framerate 8 -i p_f_%04d.png -c:v libx264 -pix_fmt yuv420p out.mp4
"""
import argparse
import io
import os
import glob
import numpy as np
from multiprocessing import Pool
from rembg import remove, new_session
from PIL import Image

BAND = (520, 605)
OFFSET = 25


def parse_size(text):
    w, h = text.split('x')
    return int(w), int(h)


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
    out_dir, small_size, big_size = OUT
    name = os.path.basename(path)
    outp = os.path.join(out_dir, 'p_' + name)
    if os.path.exists(outp):
        return name + ' (skip)'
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
    band[mask] = 0
    comp[y0:y1, :, :] = band
    small = Image.fromarray(comp.astype(np.uint8)).resize(small_size, Image.LANCZOS)
    big = small.resize(big_size, Image.NEAREST)
    big.save(outp)
    return name


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', required=True, help='input dir with f_*.png')
    ap.add_argument('--out', required=True, help='output dir for p_f_*.png')
    ap.add_argument('--band', default='520:605', help='subtitle band y0:y1')
    ap.add_argument('--offset', type=int, default=25,
                    help='continuity check distance in px')
    ap.add_argument('--small', default='72x134', help='pixelated size WxH')
    ap.add_argument('--big', default='720x1340', help='upscaled size WxH')
    args = ap.parse_args()
    y0, y1 = (int(v) for v in args.band.split(':'))
    BAND = (y0, y1)
    OFFSET = args.offset
    OUT = (args.out, parse_size(args.small), parse_size(args.big))
    os.makedirs(args.out, exist_ok=True)
    files = sorted(glob.glob(os.path.join(args.frames, 'f_*.png')))
    print('total frames:', len(files))
    with Pool(4) as pool:
        for i, name in enumerate(pool.imap_unordered(process, files, chunksize=4)):
            if (i + 1) % 20 == 0:
                print(f'{i + 1}/{len(files)} done, last: {name}', flush=True)
    print('ALL DONE')
