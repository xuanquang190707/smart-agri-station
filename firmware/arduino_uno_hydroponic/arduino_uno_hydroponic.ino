#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>
#include <Servo.h>
#include <SoftwareSerial.h>
#include <EEPROM.h>

// ============================================================================
// TRẠM ƯƠM MẦM THỦY CANH TỰ ĐỘNG (EBB & FLOW MINI + CẢM BIẾN TDS)
// Dùng cho giá thể bông khoáng Rockwool / đá Vermiculite hoặc mút xốp
// G1 (Ngày 1–4): Ủ nảy mầm — LED tắt, sưởi 24–26°C, giữ ẩm 80–90%, nước pH ~5.5
// G2 (Ngày 5–21): Cây con — LED 14h/10h, TẮT SƯỞI tránh thối rễ, dinh dưỡng 200–400 ppm
// ============================================================================

// --- KHAI BÁO CHÂN KẾT NỐI ---
#define DHTPIN 2
#define DHTTYPE DHT22
#define TDS_PIN A0      // Đầu dò cảm biến TDS analog thả trong bình chứa dinh dưỡng
#define MODE_BTN 8
#define SERVO_PIN 9

#define RELAY_PUMP 4    // Kênh 1: Bơm tưới ngấm đáy (Ebb & Flow mini)
#define RELAY_HEAT 5    // Kênh 2: Tấm sưởi đáy (chỉ dùng ở G1)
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

// --- NGƯỠNG 2 GIAI ĐOẠN THỦY CANH ---
// G1: Ủ nảy mầm (Ngày 1–4)
const float G1_TEMP_MIN     = 24.0;
const float G1_TEMP_MAX     = 26.0; // Tắt tấm sưởi khi đạt >= 26.0°C
const float G1_FAN_TEMP_ON  = 28.5; // Chỉ mở mái/bật quạt khi quá nóng
const float G1_FAN_HUM_ON   = 92.0; // Giữ ẩm cao 80–90%, xả khi vượt 92%

// G2: Nuôi cây con (Ngày 5–21) — TẮT HẲN TẤM SƯỞI tránh nóng nước gây thối rễ
const float G2_FAN_TEMP_ON  = 28.0; // Mở mái + quạt khi > 28°C
const float G2_FAN_TEMP_OFF = 26.5;
const float G2_FAN_HUM_ON   = 75.0; // Mở mái + quạt khi độ ẩm > 75%
const float G2_FAN_HUM_OFF  = 70.0;

// Hiệu chuẩn cảm biến TDS analog (so với bút đo TDS cầm tay rồi chỉnh hệ số này)
const float TDS_K_FACTOR = 1.0;

// Chu kỳ chiếu sáng G2: 14 giờ sáng / 10 giờ tối (trong khoảng khuyến nghị 12–16h/ngày)
const unsigned long LED_ON_DURATION  = 14UL * 3600UL * 1000UL;
const unsigned long LED_OFF_DURATION = 10UL * 3600UL * 1000UL;

// Lịch tưới ngấm đáy Ebb & Flow mini (Auto)
// Mặc định: 2 lần/ngày (mỗi 12 giờ), bơm chạy 90 giây (1.5 phút) rồi xả rút về bình chứa.
// Đổi EBB_INTERVAL_MS sang 24UL * 3600UL * 1000UL nếu chỉ muốn tưới 1 lần/ngày.
const unsigned long EBB_INTERVAL_MS    = 12UL * 3600UL * 1000UL;
const unsigned long EBB_DURATION_MS    = 90000UL;   // 1.5 phút (trong khoảng 1–2 phút)
const unsigned long PUMP_MANUAL_MAX_MS = 180000UL;  // Ngắt an toàn tối đa 3 phút ở chế độ Thủ công

// Thông số thời gian & giới hạn
const unsigned long SENSOR_INTERVAL_MS = 2000UL;
const unsigned long SERVO_DETACH_MS    = 600UL;
const unsigned long BTN_DEBOUNCE_MS    = 50UL;
const unsigned long IP_BANNER_MS       = 5000UL;
const size_t MAX_RX_LEN                = 64;
const uint8_t TDS_SAMPLES              = 15;

DHT dht(DHTPIN, DHTTYPE);
LiquidCrystal_I2C lcd(0x27, 16, 2); // Đổi sang 0x3F nếu LCD không hiện chữ
Servo roofServo;
SoftwareSerial espSerial(ESP_RX_PIN, ESP_TX_PIN);

int stage = 1;           // 1 = Ủ nảy mầm (1–4 ngày), 2 = Cây con (5–21 ngày)
bool autoMode = true;    // true = Tự động, false = Điều khiển tay từ Web
bool pumpState = false, heatState = false, fanState = false, ledState = false;

float lastTemp = 0.0, lastHum = 0.0;
int lastTds = 0;         // ppm
bool sensorOk = false;

int currentRoofAngle = -1;
bool servoAttached = false;
unsigned long servoDetachAt = 0;

unsigned long lastSensorRead = 0;
unsigned long lastEbbCycleStart = 0;
unsigned long pumpStartTime = 0;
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

// Đọc cảm biến TDS analog (lọc trung vị 15 mẫu + bù nhiệt theo công thức Gravity TDS)
int readTdsPpm(float tempC) {
  int samples[TDS_SAMPLES];
  for (uint8_t i = 0; i < TDS_SAMPLES; i++) {
    samples[i] = analogRead(TDS_PIN);
    delay(2);
  }

  // Sắp xếp tăng dần để lấy giá trị trung vị (loại bỏ nhiễu đột biến)
  for (uint8_t i = 0; i < TDS_SAMPLES - 1; i++) {
    for (uint8_t j = 0; j < TDS_SAMPLES - i - 1; j++) {
      if (samples[j] > samples[j + 1]) {
        int tmp = samples[j];
        samples[j] = samples[j + 1];
        samples[j + 1] = tmp;
      }
    }
  }

  int medianAdc = samples[TDS_SAMPLES / 2];
  float avgVoltage = medianAdc * (5.0 / 1024.0);
  float compTemp = sensorOk ? tempC : 25.0;
  float compCoeff = 1.0 + 0.02 * (compTemp - 25.0);
  float v = avgVoltage / compCoeff;

  float tds = (133.42 * v * v * v - 255.86 * v * v + 857.39 * v) * 0.5 * TDS_K_FACTOR;
  if (tds < 0.0) tds = 0.0;
  if (tds > 3000.0) tds = 3000.0;
  return (int)(tds + 0.5);
}

void setup() {
  // Khắc phục lỗi relay kích LOW bị đóng nháy khi khởi động
  digitalWrite(RELAY_PUMP, RELAY_OFF);
  digitalWrite(RELAY_HEAT, RELAY_OFF);
  digitalWrite(RELAY_FAN,  RELAY_OFF);
  digitalWrite(RELAY_LED,  RELAY_OFF);

  pinMode(RELAY_PUMP, OUTPUT);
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
  unsigned long now = millis();
  ledCycleStart = now;
  lastEbbCycleStart = now; // Chờ hết chu kỳ đầu (hoặc bấm tay) mới bơm, tránh tràn khay khi vừa cấp điện
  setRoofAngle(0, now);
  applyOutputs();

  printLcdLine(0, "UOM THUY CANH");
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
    if (!isnan(temp) && !isnan(hum)) {
      lastTemp = temp;
      lastHum = hum;
      sensorOk = true;
    } else {
      sensorOk = false;
    }

    lastTds = readTdsPpm(lastTemp);

    if (sensorOk) {
      if (autoMode) {
        runAutoControl(now, lastTemp, lastHum);
      }
      applyOutputs();
      sendDataToEsp();
    }
    updateLcd(now);
  }

  // Kiểm soát thời gian chạy bơm Ebb & Flow (cả tự động và giới hạn an toàn thủ công)
  if (autoMode) {
    if (!pumpState && (now - lastEbbCycleStart >= EBB_INTERVAL_MS)) {
      pumpState = true;
      pumpStartTime = now;
      lastEbbCycleStart = now;
      digitalWrite(RELAY_PUMP, RELAY_ON);
      updateLcd(now);
      sendDataToEsp();
    } else if (pumpState && (now - pumpStartTime >= EBB_DURATION_MS)) {
      pumpState = false;
      digitalWrite(RELAY_PUMP, RELAY_OFF);
      updateLcd(now);
      sendDataToEsp();
    }
  } else {
    if (pumpState && (now - pumpStartTime >= PUMP_MANUAL_MAX_MS)) {
      pumpState = false;
      digitalWrite(RELAY_PUMP, RELAY_OFF);
      updateLcd(now);
      sendDataToEsp();
    }
  }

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
        runAutoControl(now, lastTemp, lastHum);
      }
      applyOutputs();
      updateLcd(now);
      sendDataToEsp();
    }
  }
}

void runAutoControl(unsigned long now, float temp, float hum) {
  if (stage == 1) {
    // G1 (Ngày 1–4): Ủ nảy mầm — LED tắt, sưởi 24–26°C, giữ ẩm cao 80–90%
    ledState = false;

    if (temp < G1_TEMP_MIN) {
      heatState = true;
    } else if (temp >= G1_TEMP_MAX) {
      heatState = false;
    }

    if (temp > G1_FAN_TEMP_ON || hum > G1_FAN_HUM_ON) {
      fanState = true;
      setRoofAngle(70, now);
    } else if (temp <= G1_FAN_TEMP_ON - 1.5 && hum <= G1_FAN_HUM_ON - 6.0) {
      fanState = false;
      setRoofAngle(0, now);
    }
  } else {
    // G2 (Ngày 5–21): Nuôi cây con — TẮT HẲN TẤM SƯỞI tránh nóng nước gây thối rễ
    heatState = false;

    if (temp > G2_FAN_TEMP_ON || hum > G2_FAN_HUM_ON) {
      fanState = true;
      setRoofAngle(70, now);
    } else if (temp <= G2_FAN_TEMP_OFF && hum <= G2_FAN_HUM_OFF) {
      fanState = false;
      setRoofAngle(0, now);
    }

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
    if (autoMode && sensorOk) {
      runAutoControl(now, lastTemp, lastHum);
    }
    stateChanged = true;
  } else if (line == "CMD:STAGE") {
    stage = (stage == 1) ? 2 : 1;
    saveStageToEeprom();
    ledCycleStart = now;
    if (autoMode && sensorOk) {
      runAutoControl(now, lastTemp, lastHum);
    }
    stateChanged = true;
  } else if (!autoMode) {
    // Giữ tên lệnh CMD:MIST để tương thích chung cả 2 firmware Uno (Kênh Relay 1 = Bơm)
    if (line == "CMD:MIST") {
      pumpState = !pumpState;
      if (pumpState) pumpStartTime = now;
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
  digitalWrite(RELAY_PUMP, pumpState ? RELAY_ON : RELAY_OFF);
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
    if (lastTds >= 1000) {
      snprintf(line0, sizeof(line0), "DHT ERR %4dppm", lastTds);
    } else {
      snprintf(line0, sizeof(line0), "DHT ERR  %3dppm", lastTds);
    }
  } else {
    char tBuf[8];
    dtostrf(lastTemp, 4, 1, tBuf);
    if (lastTds >= 1000) {
      snprintf(line0, sizeof(line0), "%sC %d%% %dp", tBuf, (int)lastHum, lastTds);
    } else {
      snprintf(line0, sizeof(line0), "%sC %d%% %dppm", tBuf, (int)lastHum, lastTds);
    }
  }
  printLcdLine(0, line0);

  // Định dạng cố định đúng 16 ký tự: "G1A P0 H0 F0 L0 "
  char line1[17];
  snprintf(line1, sizeof(line1), "G%d%c P%d H%d F%d L%d",
           stage,
           autoMode ? 'A' : 'M',
           pumpState ? 1 : 0,
           heatState ? 1 : 0,
           fanState  ? 1 : 0,
           ledState  ? 1 : 0);
  printLcdLine(1, line1);
}

void sendDataToEsp() {
  // Cờ cuối cùng 'H' báo ESP32-CAM hiển thị giao diện Ươm Thủy Canh (TDS + Tưới ngấm đáy)
  espSerial.print("DATA,");
  espSerial.print(lastTemp, 1); espSerial.print(",");
  espSerial.print((int)lastHum); espSerial.print(",");
  espSerial.print(lastTds); espSerial.print(",");
  espSerial.print(stage); espSerial.print(",");
  espSerial.print(autoMode ? 1 : 0); espSerial.print(",");
  espSerial.print(pumpState ? 1 : 0); espSerial.print(",");
  espSerial.print(heatState ? 1 : 0); espSerial.print(",");
  espSerial.print(fanState ? 1 : 0); espSerial.print(",");
  espSerial.print(ledState ? 1 : 0); espSerial.println(",H");
}
