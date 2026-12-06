#include <WiFi.h>
#include <WebServer.h>

const char* ssid = "ESP32-Robot";
const char* password = "12345678";

WebServer server(80);

#define AIN1 26
#define AIN2 25
#define PWMA 27

#define BIN1 33
#define BIN2 32
#define PWMB 14

#define STBY 4

void setMotor(int pwmPin, int in1, int in2, int speed) {
  int pwm = abs(speed);

  if (pwm < 10 && pwm > 0) pwm = 30;
  if (pwm > 85) pwm = 85;

  if (speed > 0) {
    digitalWrite(in1, HIGH);
    digitalWrite(in2, LOW);
  } else if (speed < 0) {
    digitalWrite(in1, LOW);
    digitalWrite(in2, HIGH);
  } else {
    digitalWrite(in1, LOW);
    digitalWrite(in2, LOW);
  }

  analogWrite(pwmPin, pwm * 255 / 100);
}

void handleRoot() {
  String cmd = server.arg("cmd");

  if (cmd.length() == 0) {
    server.send(200, "text/plain", "No cmd received");
    return;
  }

  Serial.println("Received: " + cmd);

  if (cmd == "STOPALL") {
    digitalWrite(STBY, LOW);
    setMotor(PWMA, AIN1, AIN2, 0);
    setMotor(PWMB, BIN1, BIN2, 0);
    server.send(200, "text/plain", "Motors stopped (STBY LOW)");
    return;
  } else {
    digitalWrite(STBY, HIGH);
  }

  int rmSpeed = 0, lmSpeed = 0;
  if (sscanf(cmd.c_str(), "RM=%d,LM=%d", &rmSpeed, &lmSpeed) == 2) {
    setMotor(PWMB, BIN1, BIN2, rmSpeed);
    setMotor(PWMA, AIN1, AIN2, lmSpeed);
    server.send(200, "text/plain", "OK");
  } else {
    server.send(200, "text/plain", "Invalid command");
  }
}

void setup() {
  Serial.begin(115200);

  pinMode(AIN1, OUTPUT);
  pinMode(AIN2, OUTPUT);
  pinMode(BIN1, OUTPUT);
  pinMode(BIN2, OUTPUT);
  pinMode(STBY, OUTPUT);

  digitalWrite(STBY, HIGH);

  WiFi.softAP(ssid, password);
  Serial.print("ESP32 AP IP: ");
  Serial.println(WiFi.softAPIP());

  server.on("/", handleRoot);
  server.begin();
}

void loop() {
  server.handleClient();
}