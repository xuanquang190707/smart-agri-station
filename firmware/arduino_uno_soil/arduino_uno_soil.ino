#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>
#include <Servo.h>
#include <SoftwareSerial.h>
#include <EEPROM.h>

// ============================================================================
// TRẠM ƯƠM MẦM BẦU ĐẤT (PHUN SƯƠNG + CẢM BIẾN ĐỘ ẨM ĐẤT ĐIỆN DUNG)
// Phiên bản thay thế nếu bạn không dùng chế độ Ươm Thủy Canh (Ebb & Flow + TDS).
// ============================================================================

// --- KHAI BÁO CHÂN KẾT NỐI ---
#define DHTPIN 2
#define DHTTYPE DHT22
#define SOIL_PIN A0
#define MODE_BTN 8
#define SERVO_PIN 9

#define RELAY_MIST 4    // Kênh 1: Bơm phun sương
#define RELAY_HEAT 5    // Kênh 2: Tấm sưởi đáy
#define RELAY_FAN  6    // Kênh 3: Quạt hút
#define RELAY_LED  7    // Kênh 4: Đèn LED quang hợp

#define ESP_RX_PIN 10   // Nối trực tiếp với U0T (TX) của ESP32-CAM
#define ESP_TX_PIN 11   // Nối qua cầu chia áp 1k/2k vào U0R (RX) của ESP32-CAM

#define RELAY_ON  LOW
#define RELAY_OFF HIGH

// --- CẤU HÌNH EEPROM (LƯU GIAI ĐOẠN G1/G2 KHI MẤT ĐIỆN) ---
const uint8_t EEPROM_MAGIC_ADDR = 0;
const uint8_t EEPROM_STAGE_ADDR = 1;
const uint8_t EEPROM_MAGIC_VAL  = 0xA5;

// --- NGƯỠNG 2 GIAI ĐOẠN ---
// Mặc định (25.5-29.5°C) hợp với cà chua, ớt, dưa leo, rau muống (ưa ấm).
// Nếu ươm xà lách / các loại cải (ưa mát), hạ xuống khoảng 18.0-22.0°C.
const float G1_TEMP_MIN = 25.5, G1_TEMP_MAX = 29.5, G1_HUM_MIN = 80.0;
const int   G1_SOIL_MIN = 75;

const float G2_TEMP_MIN = 22.0, G2_TEMP_MAX = 28.5, G2_HUM_MIN = 68.0;
const int   G2_SOIL_MIN = 65;

// Hiệu chuẩn cảm biến độ ẩm đất điện dung (đọc ADC thực tế rồi cập nhật)
const int SOIL_DRY_VAL = 850;
const int SOIL_WET_VAL = 380;

// Chu kỳ chiếu sáng G2: 14 giờ sáng / 10 giờ tối
const unsigned long LED_ON_DURATION  = 14UL * 3600UL * 1000UL;
const unsigned long LED_OFF_DURATION = 10UL * 3600UL * 1000UL;

// Thông số thời gian & giới hạn
const unsigned long SENSOR_INTERVAL_MS   = 2000UL;
const unsigned long MIST_AUTO_MAX_MS     = 4000UL;
const unsigned long MIST_MANUAL_MAX_MS   = 6000UL;
const unsigned long MIST_COOLDOWN_MS     = 180000UL;
const unsigned long SERVO_DETACH_MS      = 600UL;
const unsigned long BTN_DEBOUNCE_MS      = 50UL;
const unsigned long IP_BANNER_MS         = 5000UL;
const size_t MAX_RX_LEN                  = 64;

DHT dht(DHTPIN, DHTTYPE);
LiquidCrystal_I2C lcd(0x27, 16, 2); // Đổi sang 0x3F nếu LCD không hiện chữ
Servo roofServo;
SoftwareSerial espSerial(ESP_RX_PIN, ESP_TX_PIN);

int stage = 1;           // 1 = Ủ hạt, 2 = Cây non
bool autoMode = true;    // true = Tự động, false = Điều khiển tay từ Web
bool mistState = false, heatState = false, fanState = false, ledState = false;

float lastTemp = 0.0, lastHum = 0.0;
int lastSoil = 0;
bool sensorOk = false;

int currentRoofAngle = -1;
bool servoAttached = false;
unsigned long servoDetachAt = 0;

unsigned long lastSensorRead = 0;
unsigned long mistStartTime = 0;
unsigned long mistCooldownStart = 0;
bool inMistCooldown = false;
unsigned long ledCycleStart = 0;

// Chống dội nút nhấn không chặn (non-blocking)
bool rawBtnLast = HIGH;
bool stableBtnState = HIGH;
unsigned long btnDebounceAt = 0;

// Đọc lệnh UART an toàn
String rxBuffer = "";

// Hiển thị IP tạm thời trên LCD 1602 khi ESP32-CAM kết nối Wi-Fi
String lastIp = "";
unsigned long ipBannerUntil = 0;

void loadStageFromEeprom() {
  if (EEPROM.read(EEPROM_MAGIC_ADDR) == EEPROM_MAGIC_VAL) {
    uint8_t saved = EEPROM.read(EEPROM_STAGE_ADDR);
    if (saved == 1 || saved == 2) {
      stage = saved;
      return;
    }
  }
  stage = 1;
  EEPROM.update(EEPROM_MAGIC_ADDR, EEPROM_MAGIC_VAL);
  EEPROM.update(EEPROM_STAGE_ADDR, (uint8_t)stage);
}

void saveStageToEeprom() {
  EEPROM.update(EEPROM_MAGIC_ADDR, EEPROM_MAGIC_VAL);
  EEPROM.update(EEPROM_STAGE_ADDR, (uint8_t)stage);
}

// Chỉ attach Servo khi cần đổi góc rồi tự detach sau 600ms để tránh xung đột ngắt với SoftwareSerial
void setRoofAngle(int angle, unsigned long now) {
  if (angle == currentRoofAngle) return;
  currentRoofAngle = angle;
  if (!servoAttached) {
    roofServo.attach(SERVO_PIN);
    servoAttached = true;
  }
  roofServo.write(angle);
  servoDetachAt = now + SERVO_DETACH_MS;
}

void serviceServo(unsigned long now) {
  if (servoAttached && (long)(now - servoDetachAt) >= 0) {
    roofServo.detach();
    servoAttached = false;
  }
}

void printLcdLine(uint8_t row, const char* text) {
  char buf[17];
  size_t len = strlen(text);
  for (uint8_t i = 0; i < 16; i++) {
    buf[i] = (i < len) ? text[i] : ' ';
  }
  buf[16] = '\0';
  lcd.setCursor(0, row);
  lcd.print(buf);
}

void setup() {
  // Khắc phục lỗi relay kích LOW bị đóng nháy khi khởi động:
  // Ghi mức RELAY_OFF trước khi chuyển chân sang OUTPUT.
  digitalWrite(RELAY_MIST, RELAY_OFF);
  digitalWrite(RELAY_HEAT, RELAY_OFF);
  digitalWrite(RELAY_FAN,  RELAY_OFF);
  digitalWrite(RELAY_LED,  RELAY_OFF);

  pinMode(RELAY_MIST, OUTPUT);
  pinMode(RELAY_HEAT, OUTPUT);
  pinMode(RELAY_FAN,  OUTPUT);
  pinMode(RELAY_LED,  OUTPUT);
  pinMode(MODE_BTN,   INPUT_PULLUP);

  Serial.begin(9600);
  espSerial.begin(9600);
  dht.begin();
  lcd.init();
  lcd.backlight();

  loadStageFromEeprom();
  ledCycleStart = millis();
  setRoofAngle(0, ledCycleStart);
  applyOutputs();

  printLcdLine(0, "TRAM UOM MAM");
  printLcdLine(1, (stage == 1) ? "Khoi dong: G1" : "Khoi dong: G2");
  sendDataToEsp();
}

void loop() {
  unsigned long now = millis();

  serviceServo(now);
  readEspCommands(now);
  handleModeButton(now);

  if (now - lastSensorRead >= SENSOR_INTERVAL_MS) {
    lastSensorRead = now;

    float temp = dht.readTemperature();
    float hum  = dht.readHumidity();
    int rawSoil = analogRead(SOIL_PIN);
    lastSoil = constrain(map(rawSoil, SOIL_DRY_VAL, SOIL_WET_VAL, 0, 100), 0, 100);

    if (!isnan(temp) && !isnan(hum)) {
      lastTemp = temp;
      lastHum = hum;
      sensorOk = true;

      if (autoMode) {
        runAutoControl(now, lastTemp, lastHum, lastSoil);
      }
      applyOutputs();
      sendDataToEsp();
    } else {
      sensorOk = false;
    }
    updateLcd(now);
  }

  unsigned long maxMist = autoMode ? MIST_AUTO_MAX_MS : MIST_MANUAL_MAX_MS;
  if (mistState && (now - mistStartTime >= maxMist)) {
    mistState = false;
    digitalWrite(RELAY_MIST, RELAY_OFF);
    if (autoMode) {
      inMistCooldown = true;
      mistCooldownStart = now;
    }
    updateLcd(now);
    sendDataToEsp();
  }

  if (inMistCooldown && (now - mistCooldownStart >= MIST_COOLDOWN_MS)) {
    inMistCooldown = false;
  }

  // Khi hết 5 giây hiển thị IP banner thì vẽ lại thông số bình thường
  if (ipBannerUntil != 0 && (long)(now - ipBannerUntil) >= 0) {
    ipBannerUntil = 0;
    updateLcd(now);
  }
}

void handleModeButton(unsigned long now) {
  bool rawBtn = digitalRead(MODE_BTN);
  if (rawBtn != rawBtnLast) {
    rawBtnLast = rawBtn;
    btnDebounceAt = now;
  }

  if ((now - btnDebounceAt >= BTN_DEBOUNCE_MS) && (rawBtn != stableBtnState)) {
    stableBtnState = rawBtn;
    if (stableBtnState == LOW) {
      stage = (stage == 1) ? 2 : 1;
      saveStageToEeprom();
      ledCycleStart = now;

      if (autoMode && sensorOk) {
        runAutoControl(now, lastTemp, lastHum, lastSoil);
      }
      applyOutputs();
      updateLcd(now);
      sendDataToEsp();
    }
  }
}

void runAutoControl(unsigned long now, float temp, float hum, int soilPct) {
  float tMin = (stage == 1) ? G1_TEMP_MIN : G2_TEMP_MIN;
  float tMax = (stage == 1) ? G1_TEMP_MAX : G2_TEMP_MAX;
  float hMin = (stage == 1) ? G1_HUM_MIN  : G2_HUM_MIN;
  int   sMin = (stage == 1) ? G1_SOIL_MIN : G2_SOIL_MIN;

  // Tấm sưởi có dải trễ Hysteresis 1.5°C
  if (temp < tMin) {
    heatState = true;
  } else if (temp >= tMin + 1.5) {
    heatState = false;
  }

  // Quạt hút & Servo mở mái có dải trễ Hysteresis
  if (temp > tMax || hum > 92.0) {
    fanState = true;
    setRoofAngle(70, now);
  } else if (temp <= tMax - 1.5 && hum <= 86.0) {
    fanState = false;
    setRoofAngle(0, now);
  }

  // Phun sương nhịp ngắn 4s nghỉ 3 phút, không phun khi quạt hút đang mở
  if (!mistState && !inMistCooldown) {
    if ((hum < hMin || soilPct < sMin) && !fanState) {
      mistState = true;
      mistStartTime = now;
    }
  }

  // Đèn LED quang hợp: tắt ở G1, chu kỳ 14h/10h ở G2
  if (stage == 1) {
    ledState = false;
  } else {
    unsigned long elapsed = (now - ledCycleStart) % (LED_ON_DURATION + LED_OFF_DURATION);
    ledState = (elapsed < LED_ON_DURATION);
  }
}

void readEspCommands(unsigned long now) {
  while (espSerial.available()) {
    char c = espSerial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      rxBuffer.trim();
      if (rxBuffer.length() > 0) {
        handleUartLine(rxBuffer, now);
      }
      rxBuffer = "";
    } else if (rxBuffer.length() < MAX_RX_LEN) {
      rxBuffer += c;
    } else {
      // Bỏ gói tin bị nhiễu/quá dài
      rxBuffer = "";
    }
  }
}

void handleUartLine(const String& line, unsigned long now) {
  if (line.startsWith("IP,")) {
    lastIp = line.substring(3);
    lastIp.trim();
    if (lastIp.length() > 0) {
      ipBannerUntil = now + IP_BANNER_MS;
      updateLcd(now);
    }
    return;
  }

  bool stateChanged = false;

  if (line == "CMD:MODE") {
    autoMode = !autoMode;
    inMistCooldown = false;
    if (autoMode && sensorOk) {
      runAutoControl(now, lastTemp, lastHum, lastSoil);
    }
    stateChanged = true;
  } else if (line == "CMD:STAGE") {
    stage = (stage == 1) ? 2 : 1;
    saveStageToEeprom();
    ledCycleStart = now;
    if (autoMode && sensorOk) {
      runAutoControl(now, lastTemp, lastHum, lastSoil);
    }
    stateChanged = true;
  } else if (!autoMode) {
    if (line == "CMD:MIST") {
      mistState = !mistState;
      if (mistState) mistStartTime = now;
      stateChanged = true;
    } else if (line == "CMD:HEAT") {
      heatState = !heatState;
      stateChanged = true;
    } else if (line == "CMD:FAN") {
      fanState = !fanState;
      setRoofAngle(fanState ? 70 : 0, now);
      stateChanged = true;
    } else if (line == "CMD:LED") {
      ledState = !ledState;
      stateChanged = true;
    }
  }

  if (stateChanged) {
    applyOutputs();
    updateLcd(now);
    sendDataToEsp();
  }
}

void applyOutputs() {
  digitalWrite(RELAY_MIST, mistState ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_HEAT, heatState ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_FAN,  fanState  ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_LED,  ledState  ? RELAY_ON : RELAY_OFF);
}

void updateLcd(unsigned long now) {
  if (ipBannerUntil != 0 && (long)(now - ipBannerUntil) < 0) {
    printLcdLine(0, "WEB ESP32-CAM:");
    printLcdLine(1, lastIp.c_str());
    return;
  }

  char line0[17];
  if (!sensorOk) {
    snprintf(line0, sizeof(line0), "DHT ERR  S:%3d%%", lastSoil);
  } else {
    char tBuf[8];
    dtostrf(lastTemp, 4, 1, tBuf);
    snprintf(line0, sizeof(line0), "%sC %d%% S%d%%", tBuf, (int)lastHum, lastSoil);
  }
  printLcdLine(0, line0);

  // Định dạng cố định đúng 16 ký tự: "G1A M0 H0 F0 L0 "
  char line1[17];
  snprintf(line1, sizeof(line1), "G%d%c M%d H%d F%d L%d",
           stage,
           autoMode ? 'A' : 'M',
           mistState ? 1 : 0,
           heatState ? 1 : 0,
           fanState  ? 1 : 0,
           ledState  ? 1 : 0);
  printLcdLine(1, line1);
}

void sendDataToEsp() {
  // Cờ cuối cùng 'S' báo ESP32-CAM hiển thị giao diện Bầu Đất (Độ ẩm đất + Phun sương)
  espSerial.print("DATA,");
  espSerial.print(lastTemp, 1); espSerial.print(",");
  espSerial.print((int)lastHum); espSerial.print(",");
  espSerial.print(lastSoil); espSerial.print(",");
  espSerial.print(stage); espSerial.print(",");
  espSerial.print(autoMode ? 1 : 0); espSerial.print(",");
  espSerial.print(mistState ? 1 : 0); espSerial.print(",");
  espSerial.print(heatState ? 1 : 0); espSerial.print(",");
  espSerial.print(fanState ? 1 : 0); espSerial.print(",");
  espSerial.print(ledState ? 1 : 0); espSerial.println(",S");
}
