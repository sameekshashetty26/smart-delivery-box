#include <Servo.h>
#include "HX711.h"

// ----- Servo (trapdoor) -----
Servo trapdoorServo;
const int SERVO_PIN = 9;

// ----- HX711 (load cell / weight) -----
const int HX_DT = 5;
const int HX_SCK = 6;
HX711 scale;

// ----- PIR (motion sensor) -----
const int PIR_PIN = 7;

void setup() {
  Serial.begin(9600);

  trapdoorServo.attach(SERVO_PIN);
  trapdoorServo.write(0);       // start closed

  scale.begin(HX_DT, HX_SCK);
  scale.set_scale();            // calibrate later with a known weight
  scale.tare();                 // zero it out

  pinMode(PIR_PIN, INPUT);
}

void loop() {
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();

    if (command == "OPEN") {
      trapdoorServo.write(90);
      Serial.println("DOOR_OPENED");
    }
    else if (command == "CLOSE") {
      trapdoorServo.write(0);
      Serial.println("DOOR_CLOSED");
    }
    else if (command == "GET_WEIGHT") {
      float weight = scale.get_units(10);   // average of 10 readings
      Serial.println(weight);
    }
    else if (command == "GET_MOTION") {
      int motion = digitalRead(PIR_PIN);
      Serial.println(motion);               // 1 = motion, 0 = none
    }
  }
}