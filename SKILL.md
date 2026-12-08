# Video to OLED Pixels

## When to use it

- The user sends a video and wants it playing as a black and white pixel animation on the 0.96 inch SSD1306 OLED driven by an ESP32-S3.
- The usual source is a phone screen recording of people dancing, with a status bar, black bars and burned in subtitles.
- The output is a player sketch plus a frames header, ready to upload from Arduino IDE.

## Prerequisites

- `ffmpeg` on the PATH for probing, cropping and frame extraction.
- A Python with rembg, Pillow, numpy and scipy installed. Run every script in `scripts/` with that Python.
- Arduino IDE with the ESP32 board package and the U8g2 library installed. No other Arduino library is needed.
- An ESP32-S3 board wired to a 0.96 inch SSD1306 OLED over I2C, SDA on GPIO8 and SCL on GPIO9.

## Before you start

- Settle the project slug, the start screen title text and the orientation before running anything. Use portrait for phone videos. Reuse the last project choices when the user names no new ones.
- Ask only when a choice changes the build. A missing title or slug is a reason to ask once, not a reason to guess.
- Create one work folder per project, with subfolders `frames`, `masks` and `preview`. Keep every intermediate file there.
- Probe the source with `ffprobe` and record the resolution, frame rate, duration and audio streams. Look at one extracted frame to find the content box and the subtitle band. Measure both from the frame, never guess them.

## Extract frames

- Crop away the phone status bar, the Dynamic Island and the black bars with `ffmpeg`, then extract PNG frames at 8 frames per second. Eight frames per second keeps the motion readable and the data small enough to fit.
- Name the frames `f_0001.png`, `f_0002.png` and so on, in the `frames` folder.
- Check the first, a middle and the last frame by eye. Confirm the people are fully in frame and the crop did not cut off feet or heads.
- When the clip is longer than about 40 seconds, warn the user that the frame data may not fit and offer a shorter clip or 6 frames per second.

## Make the silhouette masks

- Run `scripts/step1_extract_masks.py` with the Python from the prerequisites. It always passes `new_session('u2net')` to rembg explicitly.
- The script repaints subtitle pixels black before matting, in the measured subtitle band. Yellow cores, white halos and neutral gray outlines all count as subtitle pixels.
- After matting it keeps a mask pixel in the subtitle band only when the mask is also present 25 pixels above and 25 pixels below it. This removes subtitle residue that overlaps the dancers legs.
- It then removes warm colored pixels from the band after compositing on black, and writes one binary mask per frame, white for the person and black for the background.
- Use the mask itself as the picture. Never threshold the original brightness, because black suits on a black background would vanish.
- The script also writes `mask_areas.json` with the white pixel count of every frame. Read it before the next step.

## Fix flicker and pack the frames

- Run `scripts/step2_build_frames.py` with the Python from the prerequisites. It flags a frame when its mask area drops below 70 percent of the median of its two neighbors on each side, and replaces it with the previous good mask.
- It applies a 3 by 3 binary closing to fill small holes, then resizes each mask to 64 by 119, thresholds it at 128 and pastes it centered on a 64 by 128 black canvas.
- It packs each frame as 1024 bytes in XBM order, one byte per 8 horizontal pixels with the least significant bit on the left, and writes `frames.h` with `PROGMEM` and `FRAME_COUNT`.
- It writes `oled_fix_report.json` with the fixed frames and the largest adjacent frame jump before and after the fix. Read the report. Several replaced frames in a row show up as a freeze in playback, so tell the user about it instead of hiding it.
- Check the size. Frame data is frames times 1024 bytes. With 291 frames that is about 298 KB, and it must fit the default 1.2 MB application partition together with the player code. Drop to 6 frames per second when it does not fit.

## Write the player

- Copy `references/player_template.ino` into the project folder and replace `__PROJECT_SLUG__` and `__PROJECT_TITLE__` with the real values. The folder name and the `.ino` file name must match the slug.
- The player uses U8g2 only, because the Adafruit default font has no Chinese. The user already has U8g2 installed, so no new library is needed.
- It sets `setDisplayRotation(U8G2_R1)` for a logical portrait screen of 64 by 128, with `Wire.begin(8, 9)` and I2C address `0x3C`.
- The start screen shows the title in the `wqy16` Chinese font with a small random shake each frame, 20 drifting particles and a two line hint in the `wqy12` font. It loops until BOOT is pressed.
- BOOT on GPIO0 starts playback with a 200 ms debounce. During playback BOOT pauses and resumes. Playback draws one frame every 125 ms with `drawXBMP` and loops.
- Verify every title and hint character exists in the `wqy16` and `wqy12` fonts before delivery. Copy `references/test_glyph.c` beside the U8g2 font sources from the official U8g2 repo, put the Unicode values of the characters you need in its codes array and compile it. A missing glyph shows as a blank on the screen.
- Tell the user to hold the screen rotated 90 degrees clockwise to view it, and to rotate it the other way when the picture is upside down.

## Verify before delivery

- Run `scripts/step3_verify.py` on the finished `frames.h`. It checks every frame is exactly 1024 bytes, checks the count matches `FRAME_COUNT` and writes upscaled sample images.
- Look at the sample images. Confirm the people are complete, nobody suddenly disappears and no subtitle text survives.
- Look at the fixed frame list in the report. A single replaced frame is fine. A run of replaced frames is a visible freeze, so name the timestamp when you report it.
- Check the start screen logic by reading the player code. No real board is available here, so say plainly that the board test is still the user's step.

## Deliver

- Hand the user the `.ino` file and `frames.h`. Both files live in the same project folder.
- Say which libraries are needed and that none are new when only U8g2 is used. Give the upload steps, the unchanged wiring and the screen direction in one short message.
- Say what is still untested on the real board and what to look for, such as the start screen, BOOT and playback.

## Phone pixel video variant

- When the user also wants a pixel video for the phone, run `scripts/phone_bw.py` on the same masks. It applies the same flicker fix and closing, then resizes each mask to 72 by 134, thresholds it at 128 and upscales it with nearest neighbor to 720 by 1340.
- For a color pixel video instead, run `scripts/phone_color.py` on the extracted frames. It runs the same subtitle repaint and rembg matting, composites the people on black and pixelates the color picture the same way.
- Assemble either set of frames at 8 frames per second with `ffmpeg` and no audio track, for example `ffmpeg -framerate 8 -i p_f_%04d.png -c:v libx264 -pix_fmt yuv420p out.mp4`.

## Alternatives for better results

- When the frame data does not fit, drop to 6 frames per second or trim the clip instead of shrinking the picture. A smaller picture makes the dancers unreadable.
- When the source has no subtitles, skip the repaint and the continuity filter and keep the plain rembg mask. The extra steps only help when text overlaps the subject.
- When the dancers wear light clothes on a light background, the mask still works, because it comes from rembg and not from brightness. Check the sample masks by eye before packing.

## Available connectors

- Use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills.
- If nothing here fits, look on the web for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md), or build a custom connector.
