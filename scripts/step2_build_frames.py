"""Step 2: flicker fix, 3x3 binary closing, pack to logical portrait 64x128
XBM and write frames.h.

Geometry (logical portrait 64 wide x 128 tall, drawn with U8g2
setDisplayRotation(U8G2_R1) so no pre-rotation is needed):
- mask is fit by width 64, height about 119, centered vertically on black,
  never squashed
- frame data is logical portrait XBM: each byte is 8 horizontal pixels, LSB
  is the leftmost pixel, 8 bytes per row, 128 rows, 1024 bytes per frame
- a frame is flagged when its mask area is below 70 percent of the median
  of its two neighbors on each side, and is replaced with the previous good
  mask

Run with the rembg venv python:
  ~/workspace/.venv-rembg/bin/python step2_build_frames.py \
      --masks <dir of m_f_*.png> --out-dir <project dir> \
      --project <name> [--preview-dir <dir>]
"""
import argparse
import os
import json
import numpy as np
from PIL import Image
from scipy import ndimage


def max_jump(a):
    d = np.abs(np.diff(a.astype(float)))
    base = np.maximum(a[:-1], a[1:]).astype(float)
    base[base == 0] = 1
    r = d / base
    return float(r.max()), int(np.argmax(r))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--masks', required=True, help='input dir with m_f_*.png')
    ap.add_argument('--out-dir', required=True, help='project dir for frames.h')
    ap.add_argument('--project', default='dance', help='project name for the header')
    ap.add_argument('--preview-dir', default=None, help='dir for sample preview PNGs')
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    preview_dir = args.preview_dir or os.path.join(args.out_dir, 'preview')
    os.makedirs(preview_dir, exist_ok=True)

    names = sorted(f for f in os.listdir(args.masks)
                   if f.startswith('m_f_') and f.endswith('.png'))
    n = len(names)
    areas = np.array([int(np.array(Image.open(os.path.join(args.masks, f))).sum() // 255)
                      for f in names])
    print('frames:', n)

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
    frames_bytes = []
    preview_idx = {i for i in (0, 40, 100, 150, 200, 250, 290) if i < n}
    for i, f in enumerate(names):
        m = ndimage.binary_closing(masks[i], structure=struct)
        img = Image.fromarray((m.astype(np.uint8) * 255), 'L')
        small = img.resize((64, 119), Image.LANCZOS)
        small = small.point(lambda v: 255 if v >= 128 else 0)
        canvas = Image.new('L', (64, 128), 0)
        canvas.paste(small, (0, 4))
        arr = np.array(canvas) > 0
        buf = bytearray(1024)
        for y in range(128):
            for k in range(8):
                b = 0
                for bit in range(8):
                    if arr[y, k * 8 + bit]:
                        b |= (1 << bit)
                buf[y * 8 + k] = b
        frames_bytes.append(bytes(buf))
        if i in preview_idx:
            canvas.resize((256, 512), Image.NEAREST).save(
                os.path.join(preview_dir, f'pv_{i:04d}.png'))
        if (i + 1) % 50 == 0:
            print(f'{i + 1}/{n} packed', flush=True)

    total = n * 1024
    with open(os.path.join(args.out_dir, 'frames.h'), 'w') as fp:
        fp.write(f'// {args.project} 跳舞动画帧数据：逻辑竖屏 64x128，XBM 格式\n')
        fp.write('// 每字节=横向 8 个像素，LSB 是最左边；每行 8 字节，共 128 行；\n')
        fp.write('// 每帧 1024 字节。配合 U8g2 setDisplayRotation(U8G2_R1) + drawXBMP 直接画，\n')
        fp.write('// 不用预旋转。白色=人，黑色=背景。\n')
        fp.write(f'// {n} 帧 x 1024 字节 = {total} 字节 ({total / 1024:.1f} KB)\n')
        fp.write('#pragma once\n#include <Arduino.h>\n\n')
        fp.write(f'const int FRAME_COUNT = {n};\n')
        fp.write('const uint8_t FRAMES[][1024] PROGMEM = {\n')
        for i, buf in enumerate(frames_bytes):
            fp.write('  {')
            fp.write(','.join(f'0x{b:02X}' for b in buf))
            fp.write('}' + (',' if i < n - 1 else '') + '\n')
        fp.write('};\n')
    print(f'frames.h written: {total} bytes of frame data ({total / 1024:.1f} KB)')

    with open(os.path.join(args.out_dir, 'oled_fix_report.json'), 'w') as fp:
        json.dump({
            'frames': n,
            'fixed_count': len(fixed),
            'fixed_frames': [names[i] for i in fixed],
            'fixed_indices': fixed,
            'max_jump_before': mj_before,
            'max_jump_before_idx': mj_before_idx,
            'max_jump_after': mj_after,
            'max_jump_after_idx': mj_after_idx,
            'frame_bytes_total': total,
        }, fp, indent=2)
    print('ALL DONE')
