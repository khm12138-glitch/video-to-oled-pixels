# video-to-oled-pixels

Turn a video of people dancing into a black-and-white pixel animation that plays on a 0.96" SSD1306 OLED driven by an ESP32-S3. Includes a shaking-title start screen with particles and BOOT-button control. Also covers a pixel-video variant for the phone.

This is a [Muse](https://muse.ai) skill: `SKILL.md` is the playbook, `scripts/` holds the pipeline, `references/` holds the Arduino player template and a font glyph test.

Built from a real project (汽车摇, "car shake"): a 36-second phone recording of three men dancing, converted to 291 frames at 8 fps and played back in a loop on the little screen.

## Hardware

- ESP32-S3 dev board
- 0.96" SSD1306 OLED, 128x64, I2C (SDA GPIO8, SCL GPIO9, address `0x3C`)
- No extra parts: the board's built-in BOOT button (GPIO0) starts and pauses playback

## Software

- `ffmpeg` on the PATH
- Python 3 with `rembg`, `Pillow`, `numpy`, `scipy`
- Arduino IDE with the ESP32 board package and the [U8g2](https://github.com/olikraus/u8g2) library

## How it works

1. **Extract frames** — crop away the phone status bar and black bars with `ffmpeg`, extract PNG frames at 8 fps.
2. **Make silhouette masks** — `scripts/step1_extract_masks.py` repaints burned-in subtitle pixels black, mattes the people out with rembg (`u2net`), applies a vertical-continuity filter inside the subtitle band so subtitle residue overlapping the dancers is removed, and writes one binary mask per frame (white = person, black = background). The mask itself is the picture: never threshold the original brightness, or black suits on a black background vanish.
3. **Fix flicker and pack** — `scripts/step2_build_frames.py` replaces frames whose mask area drops below 70% of the median of their neighbours, applies a 3x3 binary closing, resizes each mask to 64x119, centres it on a 64x128 canvas and packs it as 1024 bytes in XBM order into `frames.h` (`PROGMEM` + `FRAME_COUNT`). 291 frames is about 298 KB and fits the default 1.2 MB app partition.
4. **Player** — copy `references/player_template.ino`, replace `__PROJECT_SLUG__` and `__PROJECT_TITLE__`. U8g2 only (the Adafruit default font has no Chinese). `setDisplayRotation(U8G2_R1)` gives a logical portrait screen of 64x128. The start screen shakes the title, drifts 20 particles and waits for BOOT; BOOT starts playback, and BOOT during playback pauses/resumes. One frame every 125 ms, looping.
5. **Verify** — `scripts/step3_verify.py` checks every frame is exactly 1024 bytes, checks the count matches `FRAME_COUNT` and writes upscaled sample images to look at.

## Phone pixel video variant

- `scripts/phone_bw.py` — same masks and flicker fix, pixelated to 72x134 and upscaled to 720x1340, white silhouettes on black.
- `scripts/phone_color.py` — same subtitle repaint and matting on the colour frames, composited on black and pixelated the same way.
- Assemble with `ffmpeg -framerate 8 -i p_f_%04d.png -c:v libx264 -pix_fmt yuv420p out.mp4` (no audio).

## Repo layout

```
SKILL.md                    the playbook
skill.yaml                  skill metadata
README.md                   this file
LICENSE                     MIT
scripts/
  step1_extract_masks.py    subtitle repaint + rembg matting -> masks
  step2_build_frames.py     flicker fix + XBM pack -> frames.h
  step3_verify.py           decode frames.h back to sample images
  phone_bw.py               black-and-white phone pixel frames
  phone_color.py            colour phone pixel frames
references/
  player_template.ino       U8g2 player (replace __PROJECT_SLUG__ / __PROJECT_TITLE__)
  test_glyph.c              check title characters exist in the wqy fonts
```

## Install as a Muse skill

Copy or clone this repo to `~/workspace/custom-skills/video-to-oled-pixels/`.

## License

MIT. See [LICENSE](LICENSE).
