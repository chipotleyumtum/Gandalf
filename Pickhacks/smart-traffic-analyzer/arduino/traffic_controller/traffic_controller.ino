/*
  Smart Traffic Analyzer — Arduino Controller
  ============================================
  Wiring:
    LCD (I2C):   SDA → A4,  SCL → A5,  VCC → 5V,  GND → GND
                 (I2C address is usually 0x27; change below if needed)
    Servo:       Signal → pin 9,  VCC → 5V,  GND → GND
    PIR sensor:  OUT → pin 2,  VCC → 5V,  GND → GND

  Serial protocol (9600 baud):
    PC → Arduino:  "WALK\n" or "STOP\n"
    Arduino → PC:  "SENSOR:1\n" (motion) or "SENSOR:0\n" (no motion)
                   Only sent when value changes to avoid flooding.
*/

#include <Wire.h>
#include "rgb_lcd.h"
#include <Servo.h>

// ── Hardware config ──────────────────────────────────────────────────────────
#define PIR_PIN      2
#define SERVO_PIN    9
#define BARRIER_STOP 0    // degrees — barrier arm down (blocks crossing)
#define BARRIER_WALK 90   // degrees — barrier arm raised (crossing allowed)

rgb_lcd lcd;
Servo barrier;

// ── State ────────────────────────────────────────────────────────────────────
String  inputBuffer   = "";
int     lastSensor    = -1;   // -1 forces first send on boot
String  currentState  = "STOP";

// ── Helpers ──────────────────────────────────────────────────────────────────
void showWalk() {
  currentState = "WALK";
  barrier.write(BARRIER_WALK);
  lcd.setRGB(0, 255, 0); // Green backlight
  lcd.clear();
  lcd.setCursor(3, 0);
  lcd.print(">> WALK <<");
  lcd.setCursor(0, 1);
  lcd.print("Cross safely :)");
}

void showStop() {
  currentState = "STOP";
  barrier.write(BARRIER_STOP);
  lcd.setRGB(255, 0, 0); // Red backlight
  lcd.clear();
  lcd.setCursor(3, 0);
  lcd.print(">> STOP <<");
  lcd.setCursor(0, 1);
  lcd.print("Please wait...");
}

// ── Setup ────────────────────────────────────────────────────────────────────
void setup() {
  Serial.begin(9600);

  lcd.begin(16, 2);
  lcd.setRGB(255, 255, 255); // White backlight on boot
  lcd.setCursor(1, 0);
  lcd.print("Smart Traffic");
  lcd.setCursor(2, 1);
  lcd.print("Analyzer v1.0");
  delay(1500);

  barrier.attach(SERVO_PIN);
  pinMode(PIR_PIN, INPUT);

  showWalk();
}

// ── Loop ─────────────────────────────────────────────────────────────────────
void loop() {
  // ── Read PIR sensor; send to PC only on change ──
  int motion = digitalRead(PIR_PIN);
  if (motion != lastSensor) {
    lastSensor = motion;
    Serial.print("SENSOR:");
    Serial.println(motion);
  }

  // ── Receive commands from PC ──
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      inputBuffer.trim();
      if (inputBuffer == "WALK") {
        showWalk();
      } else if (inputBuffer == "STOP") {
        showStop();
      }
      inputBuffer = "";
    } else {
      inputBuffer += c;
    }
  }

  delay(200);
}
