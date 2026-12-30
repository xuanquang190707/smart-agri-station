// ============================================================================
// TRẠM ƯƠM MẦM 100% THỦY CANH TỰ ĐỘNG — PHIÊN BẢN v2 (1 MẠCH ESP32-S3-CAM)
// Phần cứng: ESP32-S3-WROOM-1 (N16R8) CAM + OLED 0.96" SSD1306 (3.3V) +
//            DHT22 + TDS analog + DS18B20 chống nước + Servo SG90 + 4 Relay
// Cải tiến v2:
//   - Gộp Arduino Uno + ESP32-CAM thành 1 mạch ESP32-S3-CAM (bỏ cầu chia áp UART).
//   - BỎ tấm sưởi đáy (tránh nóng nước gây thối rễ & ngủ nghỉ nhiệt ở xà lách).
//   - Relay 2 gán cho QUẠT ĐỐI LƯU NHẸ thổi ngang tán lá (chống nấm & tipburn).
//   - Đèn LED thanh TRẮNG 5000K-6500K bật đúng giờ thực NTP (06:00-20:00).
//   - Bù nhiệt cảm biến TDS bằng đầu dò nhiệt độ nước DS18B20 + cảnh báo >26°C.
//   - Lưu bền giai đoạn G1/G2 trong bộ nhớ NVS (Preferences).
// ============================================================================

#include "esp_camera.h"
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <Wire.h>
#include <Preferences.h>
#include <time.h>
#include <driver/ledc.h>
#include <DHT.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "secrets.h" // Sao chép từ secrets.example.h trước khi nạp

// --- CHÂN CAMERA OV2640 (ESP32-S3-WROOM-1 N16R8 CAM / FREENOVE) ---
#define PWDN_GPIO_NUM     -1
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM     15
#define SIOD_GPIO_NUM      4
#define SIOC_GPIO_NUM      5
#define Y9_GPIO_NUM       16
#define Y8_GPIO_NUM       17
#define Y7_GPIO_NUM       18
#define Y6_GPIO_NUM       12
#define Y5_GPIO_NUM       10
#define Y4_GPIO_NUM        8
#define Y3_GPIO_NUM        9
#define Y2_GPIO_NUM       11
#define VSYNC_GPIO_NUM     6
#define HREF_GPIO_NUM      7
#define PCLK_GPIO_NUM     13

// --- CHÂN CẢM BIẾN, MÀN HÌNH & CƠ CẤU CHẤP HÀNH (KHÔNG XUNG ĐỘT CAMERA/PSRAM) ---
#define TDS_PIN            1   // ADC1_CH0 (bắt buộc ADC1 khi dùng Wi-Fi), cấp VCC = 3.3V
#define DHT_PIN            2   // DHT22 DATA (nguồn 3.3V)
#define DS18B20_PIN       14   // Đầu dò nhiệt độ nước (trở kéo lên 4.7kΩ lên 3.3V)
#define SERVO_PIN         21   // PWM phần cứng LEDC_TIMER_1 / LEDC_CHANNEL_2
#define I2C_SDA_PIN       41   // OLED SSD1306 SDA (3.3V)
#define I2C_SCL_PIN       42   // OLED SSD1306 SCL (3.3V)
#define MODE_BTN_PIN      47   // Nút nhấn chuyển G1/G2 (INPUT_PULLUP ↔ GND)

// 4 kênh Relay (cắm jumper sang HIGH để tương thích chuẩn mức logic 3.3V)
#define RELAY_PUMP_PIN    38   // Relay 1: Bơm tưới ngấm đáy Ebb & Flow 12V
#define RELAY_CIRC_PIN    39   // Relay 2: Quạt đối lưu nhẹ thổi tán lá 12V (thay tấm sưởi)
#define RELAY_FAN_PIN     40   // Relay 3: Quạt hút xả nhiệt/ẩm 12V
#define RELAY_LED_PIN     48   // Relay 4: Đèn LED thanh trắng 5000K-6500K 12V

const bool RELAY_ACTIVE_HIGH = true; // Đổi sang false nếu dùng relay kích LOW
const uint8_t RELAY_ON  = RELAY_ACTIVE_HIGH ? HIGH : LOW;
const uint8_t RELAY_OFF = RELAY_ACTIVE_HIGH ? LOW  : HIGH;

// --- CẤU HÌNH OLED 0.96" SSD1306 ---
#define SCREEN_W 128
#define SCREEN_H  64
#define OLED_ADDR 0x3C

// --- NGƯỠNG MÔI TRƯỜNG 100% THỦY CANH (TỐI ƯU RAU ĂN LÁ VIỆT NAM) ---
const float AIR_TEMP_HIGH    = 26.5; // Bật quạt hút + mở mái 70° khi > 26.5°C
const float AIR_TEMP_LOW     = 25.0; // Đóng mái khi <= 25.0°C (Hysteresis 1.5°C)
const float G1_HUM_HIGH      = 90.0; // G1 giữ ẩm cao, xả khi > 90%
const float G1_HUM_LOW       = 84.0;
const float G2_HUM_HIGH      = 70.0; // G2 giữ thoáng tránh nấm & cháy chóp lá (tipburn)
const float G2_HUM_LOW       = 65.0;
const float WATER_TEMP_WARN  = 26.0; // Cảnh báo nước nóng (giảm DO, nguy cơ thối rễ)

// Lịch bật đèn LED trắng G2 theo giờ thực NTP (14h sáng / 10h tối)
const int LED_START_HOUR = 6;        // 06:00 sáng
const int LED_END_HOUR   = 20;       // 20:00 tối
const unsigned long LED_FALLBACK_ON_MS  = 14UL * 3600UL * 1000UL;
const unsigned long LED_FALLBACK_OFF_MS = 10UL * 3600UL * 1000UL;

// Quạt đối lưu tán lá G2 (chạy xen kẽ trong giờ sáng)
const unsigned long CIRC_ON_MS  = 15UL * 60UL * 1000UL;
const unsigned long CIRC_OFF_MS = 15UL * 60UL * 1000UL;

// Lịch bơm tưới ngấm đáy Ebb & Flow mini
const unsigned long EBB_G1_INTERVAL_MS = 24UL * 3600UL * 1000UL; // G1: 1 lần/ngày (nước sạch)
const unsigned long EBB_G2_INTERVAL_MS = 12UL * 3600UL * 1000UL; // G2: 2 lần/ngày (200-400 ppm)
const unsigned long EBB_DURATION_MS    = 90000UL;                // Chạy 90 giây rồi xả rút
const unsigned long PUMP_MANUAL_MAX_MS = 180000UL;               // Ngắt an toàn tối đa 3 phút (Thủ công)

// Hiệu chuẩn cảm biến TDS (so với bút TDS cầm tay rồi chỉnh hệ số)
const float TDS_K_FACTOR = 1.0;
const uint8_t TDS_SAMPLES = 15;

// Thông số hệ thống
const unsigned long SENSOR_INTERVAL_MS      = 2000UL;
const unsigned long SERVO_IDLE_MS           = 700UL;
const unsigned long BTN_DEBOUNCE_MS         = 50UL;
const unsigned long WIFI_CONNECT_TIMEOUT_MS = 20000UL;
const unsigned long WIFI_RECONNECT_EVERY_MS = 15000UL;
const unsigned long IP_BANNER_MS            = 6000UL;

// Servo PWM bằng LEDC Timer 1 (tránh xung đột Camera Timer 0)
const ledc_timer_t   SERVO_TIMER   = LEDC_TIMER_1;
const ledc_channel_t SERVO_CHANNEL = LEDC_CHANNEL_2;
const uint32_t       SERVO_FREQ_HZ = 50;
const uint32_t       SERVO_MAX_DUTY = (1UL << 14); // 14-bit = 16384

// --- ĐỐI TƯỢNG PHẦN CỨNG ---
DHT dht(DHT_PIN, DHT22);
OneWire oneWire(DS18B20_PIN);
DallasTemperature waterSensors(&oneWire);
Adafruit_SSD1306 oled(SCREEN_W, SCREEN_H, &Wire, -1);
WebServer server(80);
Preferences prefs;

// --- BIẾN TRẠNG THÁI ---
bool cameraOk = false;
bool oledOk = false;
bool dhtOk = false;
bool waterOk = false;
bool wifiServicesStarted = false;

int stage = 1;           // 1 = Ủ hạt (G1), 2 = Cây con (G2)
bool autoMode = true;    // true = Tự động, false = Thủ công từ Web
bool pumpState = false, circState = false, fanState = false, ledState = false;
bool waterHot = false;

float airTemp = 0.0, airHum = 0.0, waterTemp = 25.0;
int tdsPpm = 0;

int currentRoofAngle = -1;
bool servoActive = false;
unsigned long servoIdleAt = 0;

unsigned long lastSensorRead = 0;
unsigned long lastEbbCycleStart = 0;
unsigned long pumpStartTime = 0;
unsigned long ledFallbackStart = 0;
unsigned long circCycleStart = 0;
unsigned long lastWifiCheck = 0;
unsigned long ipBannerUntil = 0;
String ipStr = "Offline";

bool rawBtnLast = HIGH, stableBtnState = HIGH;
unsigned long btnDebounceAt = 0;

// --- GIAO DIỆN WEB (DARK-EMERALD, TỐI ƯU ĐIỆN THOẠI) ---
const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trạm Ươm Mầm Thủy Canh v2</title>
<style>
  body { font-family: system-ui, Arial, sans-serif; background:#0f1512; color:#eef6f1; margin:0; padding:12px; text-align:center; }
  h2 { color:#34d399; margin:6px 0 4px; font-size:19px; }
  .sub { font-size:12px; color:#93a89d; margin-bottom:10px; }
  .cam-box { max-width:480px; margin:0 auto 10px; border-radius:12px; overflow:hidden; border:2px solid #2c3f35; background:#000; min-height:170px; display:flex; align-items:center; justify-content:center; }
  img { width:100%; display:block; }
  .grid { display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; max-width:480px; margin:0 auto 10px; }
  .card { background:#1a2620; padding:10px 8px; border-radius:10px; border:1px solid #2c3f35; }
  .val { font-size:20px; font-weight:700; color:#34d399; }
  .val.hot { color:#f87171; }
  .lbl { font-size:11.5px; color:#93a89d; margin-top:3px; }
  .alert { max-width:480px; margin:0 auto 10px; padding:8px 10px; border-radius:8px; background:#451a1a; border:1px solid #dc2626; color:#fecaca; font-size:12.5px; font-weight:600; display:none; }
  .btns { display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; max-width:480px; margin:0 auto; }
  button { padding:12px 8px; border:1px solid #2c3f35; border-radius:10px; font-size:13.5px; font-weight:700; cursor:pointer; background:#1f2e27; color:#fff; }
  button.on { background:#059669; border-color:#34d399; }
  button.warn { background:#b45309; border-color:#fbbf24; }
  .foot { max-width:480px; margin:10px auto 0; font-size:11.5px; color:#93a89d; }
</style>
</head>
<body>
  <h2>🌱 TRẠM ƯƠM THỦY CANH v2</h2>
  <div class="sub">ESP32-S3-CAM · <span id="clock">--:--</span> · <span id="ipTxt">--</span></div>
  <div class="cam-box"><img id="cam" alt="Ảnh buồng ươm"></div>
  <div class="alert" id="waterAlert">⚠ Cảnh báo: Nhiệt độ nước vượt 26°C — nguy cơ tụt oxy &amp; thối rễ!</div>

  <div class="grid">
    <div class="card"><div class="val" id="tAir">--°C</div><div class="lbl">Nhiệt không khí</div></div>
    <div class="card"><div class="val" id="hAir">--%</div><div class="lbl">Độ ẩm không khí</div></div>
    <div class="card"><div class="val" id="tWat">--°C</div><div class="lbl">Nhiệt nước (DS18B20)</div></div>
    <div class="card"><div class="val" id="tds">-- ppm</div><div class="lbl">Dinh dưỡng TDS</div></div>
  </div>

  <div class="btns">
    <button id="btnStage" onclick="sendCmd('STAGE')">Giai đoạn: G1</button>
    <button id="btnMode"  onclick="sendCmd('MODE')">Chế độ: TỰ ĐỘNG</button>
    <button id="btnPump"  onclick="sendCmd('PUMP')">Bơm ngấm đáy: TẮT</button>
    <button id="btnCirc"  onclick="sendCmd('CIRC')">Quạt đối lưu: TẮT</button>
    <button id="btnFan"   onclick="sendCmd('FAN')">Quạt hút &amp; Mái: ĐÓNG</button>
    <button id="btnLed"   onclick="sendCmd('LED')">Đèn trắng: TẮT</button>
  </div>
  <div class="foot">Thủ công: Bơm tự ngắt an toàn sau 3 phút tránh tràn khay.</div>

<script>
  const camImg = document.getElementById('cam');
  let camTimer = null;
  function scheduleCam() {
    if (camTimer) clearTimeout(camTimer);
    camTimer = setTimeout(() => { camImg.src = '/capture?t=' + Date.now(); }, 1500);
  }
  camImg.onload = scheduleCam;
  camImg.onerror = scheduleCam;
  camImg.src = '/capture?t=' + Date.now();

  function setBtn(id, name, on, isAuto) {
    const el = document.getElementById(id);
    el.innerText = name + ': ' + (on ? 'BẬT' : 'TẮT');
    el.className = on ? 'on' : '';
    el.style.opacity = isAuto ? '0.68' : '1';
  }

  function applyStatus(d) {
    document.getElementById('clock').innerText = d.time || '--:--';
    document.getElementById('ipTxt').innerText = d.ip || '';
    document.getElementById('tAir').innerText = d.dhtOk ? (d.airTemp.toFixed(1) + '°C') : 'Lỗi DHT';
    document.getElementById('hAir').innerText = d.dhtOk ? (Math.round(d.airHum) + '%') : '--%';
    const tWatEl = document.getElementById('tWat');
    tWatEl.innerText = d.waterOk ? (d.waterTemp.toFixed(1) + '°C') : 'Chưa gắn';
    tWatEl.className = 'val' + (d.waterHot ? ' hot' : '');
    document.getElementById('tds').innerText = d.tds + ' ppm';
    document.getElementById('waterAlert').style.display = d.waterHot ? 'block' : 'none';

    document.getElementById('btnStage').innerText = 'Giai đoạn: ' + (d.stage === 1 ? 'G1 (Ủ hạt)' : 'G2 (Cây con)');
    const bMode = document.getElementById('btnMode');
    bMode.innerText = 'Chế độ: ' + (d.auto ? 'TỰ ĐỘNG' : 'THỦ CÔNG');
    bMode.className = d.auto ? 'on' : 'warn';

    setBtn('btnPump', 'Bơm ngấm đáy', d.pump, d.auto);
    setBtn('btnCirc', 'Quạt đối lưu', d.circ, d.auto);
    setBtn('btnFan',  'Quạt hút & Mái', d.fan, d.auto);
    setBtn('btnLed',  'Đèn trắng', d.led, d.auto);
  }

  function pollStatus() {
    fetch('/status').then(r => r.json()).then(applyStatus).catch(() => {});
  }
  function sendCmd(c) {
    fetch('/cmd?c=' + encodeURIComponent(c)).then(r => r.json()).then(applyStatus).catch(() => {});
  }
  pollStatus();
  setInterval(pollStatus, 2000);
</script>
</body>
</html>
)rawliteral";

// --- HÀM HỖ TRỢ SERVO LEDC (PWM 50 Hz PHẦN CỨNG) ---
void setupServoPwm() {
  ledc_timer_config_t tcfg = {};
  tcfg.speed_mode = LEDC_LOW_SPEED_MODE;
  tcfg.timer_num = SERVO_TIMER;
  tcfg.duty_resolution = LEDC_TIMER_14_BIT;
  tcfg.freq_hz = SERVO_FREQ_HZ;
  tcfg.clk_cfg = LEDC_AUTO_CLK;
  ledc_timer_config(&tcfg);

  ledc_channel_config_t ccfg = {};
  ccfg.gpio_num = SERVO_PIN;
  ccfg.speed_mode = LEDC_LOW_SPEED_MODE;
  ccfg.channel = SERVO_CHANNEL;
  ccfg.timer_sel = SERVO_TIMER;
  ccfg.duty = 0;
  ccfg.hpoint = 0;
  ledc_channel_config(&ccfg);
}

void setRoofAngle(int angle, unsigned long now) {
  angle = constrain(angle, 0, 120);
  if (angle == currentRoofAngle) return;
  currentRoofAngle = angle;
  // 0° ≈ 500µs, 180° ≈ 2400µs (chu kỳ 20000µs)
  uint32_t pulseUs = 500 + (uint32_t)((angle * 1900L) / 180L);
  uint32_t duty = (pulseUs * SERVO_MAX_DUTY) / 20000UL;
  ledc_set_duty(LEDC_LOW_SPEED_MODE, SERVO_CHANNEL, duty);
  ledc_update_duty(LEDC_LOW_SPEED_MODE, SERVO_CHANNEL);
  servoActive = true;
  servoIdleAt = now + SERVO_IDLE_MS;
}

void serviceServo(unsigned long now) {
  if (servoActive && (long)(now - servoIdleAt) >= 0) {
    // Ngắt xung giữ để servo không rung và không nóng
    ledc_set_duty(LEDC_LOW_SPEED_MODE, SERVO_CHANNEL, 0);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, SERVO_CHANNEL);
    servoActive = false;
  }
}

// --- HÀM ĐỌC THỜI GIAN NTP ---
String getClockText() {
  struct tm tmInfo;
  if (getLocalTime(&tmInfo, 5) && tmInfo.tm_year >= 120) {
    char buf[8];
    snprintf(buf, sizeof(buf), "%02d:%02d", tmInfo.tm_hour, tmInfo.tm_min);
    return String(buf);
  }
  return String("--:--");
}

bool shouldGrowLedBeOn(unsigned long now) {
  if (stage == 1) return false;
  struct tm tmInfo;
  if (getLocalTime(&tmInfo, 5) && tmInfo.tm_year >= 120) {
    return (tmInfo.tm_hour >= LED_START_HOUR && tmInfo.tm_hour < LED_END_HOUR);
  }
  // Dự phòng khi chưa có Wi-Fi/NTP
  unsigned long elapsed = (now - ledFallbackStart) % (LED_FALLBACK_ON_MS + LED_FALLBACK_OFF_MS);
  return (elapsed < LED_FALLBACK_ON_MS);
}

// --- HÀM ĐỌC TDS (LỌC TRUNG VỊ 15 MẪU + BÙ NHIỆT NƯỚC THẬT TỪ DS18B20) ---
int readTdsPpm(float compTempC) {
  int samples[TDS_SAMPLES];
  for (uint8_t i = 0; i < TDS_SAMPLES; i++) {
    samples[i] = analogReadMilliVolts(TDS_PIN);
    delay(2);
  }
  for (uint8_t i = 0; i < TDS_SAMPLES - 1; i++) {
    for (uint8_t j = 0; j < TDS_SAMPLES - i - 1; j++) {
      if (samples[j] > samples[j + 1]) {
        int tmp = samples[j];
        samples[j] = samples[j + 1];
        samples[j + 1] = tmp;
      }
    }
  }
  float voltageV = samples[TDS_SAMPLES / 2] / 1000.0f;
  float compCoeff = 1.0f + 0.02f * (compTempC - 25.0f);
  float v = voltageV / compCoeff;
  float tds = (133.42f * v * v * v - 255.86f * v * v + 857.39f * v) * 0.5f * TDS_K_FACTOR;
  if (tds < 0.0f) tds = 0.0f;
  if (tds > 3000.0f) tds = 3000.0f;
  return (int)(tds + 0.5f);
}

void applyOutputs() {
  digitalWrite(RELAY_PUMP_PIN, pumpState ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_CIRC_PIN, circState ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_FAN_PIN,  fanState  ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_LED_PIN,  ledState  ? RELAY_ON : RELAY_OFF);
}

void saveStage() {
  prefs.putUChar("stage", (uint8_t)stage);
}

void runAutoControl(unsigned long now) {
  // 1. Đèn LED trắng quang hợp (tắt ở G1, 14h/ngày ở G2 theo NTP)
  ledState = shouldGrowLedBeOn(now);

  // 2. Quạt đối lưu tán lá (G1 tắt; G2 chạy xen kẽ 15p bật / 15p nghỉ trong giờ sáng)
  if (stage == 2 && ledState) {
    unsigned long elapsed = (now - circCycleStart) % (CIRC_ON_MS + CIRC_OFF_MS);
    circState = (elapsed < CIRC_ON_MS);
  } else {
    circState = false;
  }

  // 3. Quạt hút xả nhiệt/ẩm & Servo mở mái (Hysteresis + bảo vệ nước nóng)
  waterHot = (waterOk && waterTemp > WATER_TEMP_WARN);
  float hHigh = (stage == 1) ? G1_HUM_HIGH : G2_HUM_HIGH;
  float hLow  = (stage == 1) ? G1_HUM_LOW  : G2_HUM_LOW;

  if ((dhtOk && (airTemp > AIR_TEMP_HIGH || airHum > hHigh)) || waterHot) {
    fanState = true;
    setRoofAngle(70, now);
  } else if ((!dhtOk || (airTemp <= AIR_TEMP_LOW && airHum <= hLow)) && !waterHot) {
    fanState = false;
    setRoofAngle(0, now);
  }
}

void updateOled(unsigned long now) {
  if (!oledOk) return;
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);

  if (ipBannerUntil != 0 && (long)(now - ipBannerUntil) < 0) {
    oled.setTextSize(1);
    oled.setCursor(0, 8);  oled.println("DA KET NOI WI-FI");
    oled.setCursor(0, 24); oled.println("Mo trinh duyet:");
    oled.setCursor(0, 38); oled.println(ipStr);
    oled.setCursor(0, 52); oled.print("http://"); oled.print(MDNS_HOST); oled.println(".local");
    oled.display();
    return;
  }

  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.printf("G%d %s  %s", stage, autoMode ? "AUTO" : "MAN ", getClockText().c_str());

  oled.drawLine(0, 10, 127, 10, SSD1306_WHITE);

  oled.setCursor(0, 15);
  if (dhtOk) {
    oled.printf("KK: %.1fC  Am: %d%%", airTemp, (int)airHum);
  } else {
    oled.print("KK: LOI CAM BIEN DHT");
  }

  oled.setCursor(0, 28);
  if (waterOk) {
    oled.printf("Nuoc: %.1fC %s", waterTemp, waterHot ? "!NONG!" : "OK");
  } else {
    oled.print("Nuoc: chua gan DS18");
  }

  oled.setCursor(0, 41);
  oled.printf("TDS : %d ppm", tdsPpm);

  oled.drawLine(0, 52, 127, 52, SSD1306_WHITE);
  oled.setCursor(0, 55);
  oled.printf("P:%d  C:%d  F:%d  L:%d",
              pumpState ? 1 : 0,
              circState ? 1 : 0,
              fanState  ? 1 : 0,
              ledState  ? 1 : 0);
  oled.display();
}

String buildStatusJson() {
  String s = "{";
  s += "\"stage\":" + String(stage);
  s += ",\"auto\":" + String(autoMode ? "true" : "false");
  s += ",\"dhtOk\":" + String(dhtOk ? "true" : "false");
  s += ",\"waterOk\":" + String(waterOk ? "true" : "false");
  s += ",\"waterHot\":" + String(waterHot ? "true" : "false");
  s += ",\"airTemp\":" + String(airTemp, 1);
  s += ",\"airHum\":" + String(airHum, 1);
  s += ",\"waterTemp\":" + String(waterTemp, 1);
  s += ",\"tds\":" + String(tdsPpm);
  s += ",\"pump\":" + String(pumpState ? "true" : "false");
  s += ",\"circ\":" + String(circState ? "true" : "false");
  s += ",\"fan\":" + String(fanState ? "true" : "false");
  s += ",\"led\":" + String(ledState ? "true" : "false");
  s += ",\"time\":\"" + getClockText() + "\"";
  s += ",\"ip\":\"" + ipStr + "\"";
  s += "}";
  return s;
}

void initCamera() {
  camera_config_t config = {};
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0       = Y2_GPIO_NUM;
  config.pin_d1       = Y3_GPIO_NUM;
  config.pin_d2       = Y4_GPIO_NUM;
  config.pin_d3       = Y5_GPIO_NUM;
  config.pin_d4       = Y6_GPIO_NUM;
  config.pin_d5       = Y7_GPIO_NUM;
  config.pin_d6       = Y8_GPIO_NUM;
  config.pin_d7       = Y9_GPIO_NUM;
  config.pin_xclk     = XCLK_GPIO_NUM;
  config.pin_pclk     = PCLK_GPIO_NUM;
  config.pin_vsync    = VSYNC_GPIO_NUM;
  config.pin_href     = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn     = PWDN_GPIO_NUM;
  config.pin_reset    = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;

  if (psramFound()) {
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 12;
    config.fb_count = 2;
    config.grab_mode = CAMERA_GRAB_LATEST;
  } else {
    config.frame_size = FRAMESIZE_CIF;
    config.jpeg_quality = 14;
    config.fb_count = 1;
  }
  cameraOk = (esp_camera_init(&config) == ESP_OK);
}

void onWifiConnected(unsigned long now) {
  ipStr = WiFi.localIP().toString();
  if (!wifiServicesStarted) {
    wifiServicesStarted = true;
    MDNS.begin(MDNS_HOST);
    configTime(TZ_OFFSET_SEC, 0, "pool.ntp.org", "time.nist.gov");
  }
  ipBannerUntil = now + IP_BANNER_MS;
  updateOled(now);
}

void setup() {
  // Ngăn relay nháy khi mới cấp điện
  digitalWrite(RELAY_PUMP_PIN, RELAY_OFF);
  digitalWrite(RELAY_CIRC_PIN, RELAY_OFF);
  digitalWrite(RELAY_FAN_PIN,  RELAY_OFF);
  digitalWrite(RELAY_LED_PIN,  RELAY_OFF);

  pinMode(RELAY_PUMP_PIN, OUTPUT);
  pinMode(RELAY_CIRC_PIN, OUTPUT);
  pinMode(RELAY_FAN_PIN,  OUTPUT);
  pinMode(RELAY_LED_PIN,  OUTPUT);
  pinMode(MODE_BTN_PIN,   INPUT_PULLUP);

  Serial.begin(115200);
  analogSetPinAttenuation(TDS_PIN, ADC_11db);

  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  if (oledOk) {
    oled.clearDisplay();
    oled.setTextColor(SSD1306_WHITE);
    oled.setTextSize(1);
    oled.setCursor(0, 16); oled.println("TRAM THUY CANH v2");
    oled.setCursor(0, 32); oled.println("ESP32-S3-CAM");
    oled.setCursor(0, 46); oled.println("Dang khoi dong...");
    oled.display();
  }

  prefs.begin("hydro_v2", false);
  uint8_t saved = prefs.getUChar("stage", 1);
  stage = (saved == 2) ? 2 : 1;

  dht.begin();
  waterSensors.begin();
  setupServoPwm();
  initCamera();

  unsigned long now = millis();
  ledFallbackStart = now;
  circCycleStart = now;
  lastEbbCycleStart = now;
  setRoofAngle(0, now);
  applyOutputs();

  WiFi.mode(WIFI_STA);
  WiFi.setHostname(MDNS_HOST);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long startAttempt = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - startAttempt < WIFI_CONNECT_TIMEOUT_MS)) {
    delay(400);
  }
  if (WiFi.status() == WL_CONNECTED) {
    onWifiConnected(millis());
  }

  server.on("/", []() { server.send_P(200, "text/html", INDEX_HTML); });
  server.on("/capture", []() {
    if (!cameraOk) { server.send(503, "text/plain", "Camera error"); return; }
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) { server.send(500, "text/plain", "Capture failed"); return; }
    server.sendHeader("Cache-Control", "no-store, no-cache, must-revalidate");
    server.send_P(200, "image/jpeg", (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
  });
  server.on("/status", []() { server.send(200, "application/json", buildStatusJson()); });
  server.on("/cmd", []() {
    unsigned long t = millis();
    if (server.hasArg("c")) {
      String c = server.arg("c");
      c.trim();
      if (c == "MODE") {
        autoMode = !autoMode;
        if (autoMode) runAutoControl(t);
      } else if (c == "STAGE") {
        stage = (stage == 1) ? 2 : 1;
        saveStage();
        ledFallbackStart = t;
        circCycleStart = t;
        if (autoMode) runAutoControl(t);
      } else if (!autoMode) {
        if (c == "PUMP") {
          pumpState = !pumpState;
          if (pumpState) pumpStartTime = t;
        } else if (c == "CIRC") {
          circState = !circState;
        } else if (c == "FAN") {
          fanState = !fanState;
          setRoofAngle(fanState ? 70 : 0, t);
        } else if (c == "LED") {
          ledState = !ledState;
        }
      }
      applyOutputs();
      updateOled(t);
    }
    server.send(200, "application/json", buildStatusJson());
  });
  server.begin();
}

void loop() {
  unsigned long now = millis();
  server.handleClient();
  serviceServo(now);

  // Nút nhấn vật lý chuyển G1/G2 (non-blocking debounce)
  bool rawBtn = digitalRead(MODE_BTN_PIN);
  if (rawBtn != rawBtnLast) { rawBtnLast = rawBtn; btnDebounceAt = now; }
  if ((now - btnDebounceAt >= BTN_DEBOUNCE_MS) && (rawBtn != stableBtnState)) {
    stableBtnState = rawBtn;
    if (stableBtnState == LOW) {
      stage = (stage == 1) ? 2 : 1;
      saveStage();
      ledFallbackStart = now;
      circCycleStart = now;
      if (autoMode) runAutoControl(now);
      applyOutputs();
      updateOled(now);
    }
  }

  // Đọc cảm biến & chạy logic tự động mỗi 2 giây
  if (now - lastSensorRead >= SENSOR_INTERVAL_MS) {
    lastSensorRead = now;

    float t = dht.readTemperature();
    float h = dht.readHumidity();
    if (!isnan(t) && !isnan(h)) {
      airTemp = t; airHum = h; dhtOk = true;
    } else {
      dhtOk = false;
    }

    waterSensors.requestTemperatures();
    float wt = waterSensors.getTempCByIndex(0);
    if (wt > -50.0f && wt < 85.0f && wt != DEVICE_DISCONNECTED_C) {
      waterTemp = wt; waterOk = true;
    } else {
      waterOk = false;
    }

    tdsPpm = readTdsPpm(waterOk ? waterTemp : 25.0f);

    if (autoMode) runAutoControl(now);
    applyOutputs();
    updateOled(now);
  }

  // Lịch bơm tưới ngấm đáy Ebb & Flow + ngắt an toàn thủ công
  if (autoMode) {
    unsigned long interval = (stage == 1) ? EBB_G1_INTERVAL_MS : EBB_G2_INTERVAL_MS;
    if (!pumpState && (now - lastEbbCycleStart >= interval)) {
      pumpState = true;
      pumpStartTime = now;
      lastEbbCycleStart = now;
      digitalWrite(RELAY_PUMP_PIN, RELAY_ON);
      updateOled(now);
    } else if (pumpState && (now - pumpStartTime >= EBB_DURATION_MS)) {
      pumpState = false;
      digitalWrite(RELAY_PUMP_PIN, RELAY_OFF);
      updateOled(now);
    }
  } else if (pumpState && (now - pumpStartTime >= PUMP_MANUAL_MAX_MS)) {
    pumpState = false;
    digitalWrite(RELAY_PUMP_PIN, RELAY_OFF);
    updateOled(now);
  }

  // Kiểm tra kết nối lại Wi-Fi nếu rớt mạng
  if (now - lastWifiCheck >= WIFI_RECONNECT_EVERY_MS) {
    lastWifiCheck = now;
    if (WiFi.status() != WL_CONNECTED) {
      WiFi.reconnect();
    } else if (!wifiServicesStarted) {
      onWifiConnected(now);
    }
  }

  if (ipBannerUntil != 0 && (long)(now - ipBannerUntil) >= 0) {
    ipBannerUntil = 0;
    updateOled(now);
  }
}
