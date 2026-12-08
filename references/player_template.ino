/*
 * 项目名：__PROJECT_TITLE__ __PROJECT_SLUG__
 * OLED 跳舞动画：ESP32-S3 + 0.96寸 SSD1306 (128x64)，竖屏播放三人跳舞剪影
 *
 * 接线跟贪吃蛇一样：OLED VCC->3V3, GND->GND, SCL->GPIO9, SDA->GPIO8
 * BOOT 键 (GPIO0)：开机界面按一下开始播；播放中按一下暂停/继续
 *
 * 需要的库：U8g2 2.36.19（已装，不用新库）
 * 板子：ESP32S3 Dev Module，端口 COM6
 *
 * 屏幕方向：动画是竖屏的，屏幕要竖着放（转 90 度）；如果画面是倒的，
 * 就反方向转。开始界面和视频帧都画在同一个 64x128 逻辑竖屏里，方向一致。
 *
 * 原理：
 *  1. 开机先显示开始界面（不自动播视频），按 BOOT 才开始播。
 *     标题“__PROJECT_TITLE__”用 U8g2 自带的文泉驿中文字体（wqy16），每帧随机
 *     抖动 x 2-3 像素、y 1 像素（像震动）；20 个粒子亮点在屏幕里飘动；
 *     底部两行小字提示（wqy12）。界面一直循环，直到按 BOOT 为止。
 *  2. 按 BOOT 进入播放：setDisplayRotation(U8G2_R1) 让逻辑画面变成
 *     64x128 竖屏，每 125 毫秒画一帧 drawXBMP（8fps），播完回到第 0 帧循环；
 *     播放中按 BOOT 暂停/继续。
 *  3. 视频帧数据在 frames.h 里（逻辑竖屏 XBM 格式，每帧 1024 字节），
 *     白色剪影是人，黑色是背景。Adafruit 默认字体没有中文，
 *     所以这里全程用 U8g2，不用 Adafruit 的库。
 */
#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>
#include "esp_system.h"
#include "frames.h"

#define PIN_BOOT 0
#define FRAME_MS 125     // 8fps
#define START_MS 50      // 开始界面刷新间隔

U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, /* reset=*/ U8X8_PIN_NONE);

enum State { ST_START, ST_PLAY };
State state = ST_START;
bool paused = false;
int frameIdx = 0;
unsigned long lastFrame = 0;
unsigned long lastBoot = 0;
unsigned long lastStart = 0;

// 粒子：逻辑竖屏 64x128 里的亮点，带速度，会飘动，碰到边绕回来
struct Particle { int8_t x, y, vx, vy; };
Particle parts[20];

void initParticles() {
  for (int i = 0; i < 20; i++) {
    parts[i].x = random(0, 64);
    parts[i].y = random(0, 128);
    parts[i].vx = random(-1, 2);
    parts[i].vy = random(0, 2);
    if (parts[i].vx == 0 && parts[i].vy == 0) parts[i].vy = 1;
  }
}

// 开始界面：在 64x128 逻辑竖屏里画
void drawStart() {
  u8g2.clearBuffer();
  // 大标题“__PROJECT_TITLE__”：每帧随机抖动 x 2-3 像素、y 1 像素
  int dx = random(-3, 4);
  int dy = random(-1, 2);
  u8g2.setFont(u8g2_font_wqy16_t_gb2312);
  int tw = u8g2.getUTF8Width("__PROJECT_TITLE__");
  u8g2.drawUTF8((64 - tw) / 2 + dx, 52 + dy, "__PROJECT_TITLE__");
  // 20 个粒子飘动
  for (int i = 0; i < 20; i++) {
    parts[i].x += parts[i].vx;
    parts[i].y += parts[i].vy;
    if (parts[i].x < 0) parts[i].x += 64;
    if (parts[i].x >= 64) parts[i].x -= 64;
    if (parts[i].y < 0) parts[i].y += 128;
    if (parts[i].y >= 128) parts[i].y -= 128;
    u8g2.drawPixel(parts[i].x, parts[i].y);
  }
  // 底部两行小字提示（一行放不下，分两行）
  u8g2.setFont(u8g2_font_wqy12_t_gb2312);
  int w1 = u8g2.getUTF8Width("按 BOOT");
  u8g2.drawUTF8((64 - w1) / 2, 104, "按 BOOT");
  int w2 = u8g2.getUTF8Width("开始");
  u8g2.drawUTF8((64 - w2) / 2, 120, "开始");
  u8g2.sendBuffer();
}

void setup() {
  pinMode(PIN_BOOT, INPUT_PULLUP);
  Wire.begin(8, 9);
  u8g2.begin();
  u8g2.setDisplayRotation(U8G2_R1);  // 逻辑竖屏 64x128
  randomSeed(esp_random());
  initParticles();
  lastStart = millis();
}

void loop() {
  unsigned long now = millis();

  // BOOT：开始界面按一下进播放；播放中按一下暂停/继续（消抖 200ms）
  if (digitalRead(PIN_BOOT) == LOW && now - lastBoot > 200) {
    lastBoot = now;
    if (state == ST_START) {
      state = ST_PLAY;
      paused = false;
      frameIdx = 0;
      lastFrame = now - FRAME_MS;  // 立刻画第一帧
    } else {
      paused = !paused;
    }
  }

  if (state == ST_START) {
    // 开始界面一直循环，直到按 BOOT 为止，不自动跳过
    if (now - lastStart >= START_MS) {
      lastStart = now;
      drawStart();
    }
  } else if (!paused && now - lastFrame >= FRAME_MS) {
    // 播放：每 125ms 一帧，播完循环
    lastFrame = now;
    u8g2.clearBuffer();
    u8g2.drawXBMP(0, 0, 64, 128, FRAMES[frameIdx]);
    u8g2.sendBuffer();
    frameIdx = (frameIdx + 1) % FRAME_COUNT;
  }
}
