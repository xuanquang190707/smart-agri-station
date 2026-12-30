// ============================================================================
// TRẠM ƯƠM MẦM 100% THỦY CANH TỰ ĐỘNG — PHIÊN BẢN v2.2 (ESP32-S3-CAM)
// Hệ thống TƯỚI KÉP: THỦY TRIỀU (Ebb & Flow) + TƯỚI MƯA NHẸ (Top Micro-Rain)
//   - Relay 1 (GPIO 38): Bơm 1 — Thủy triều dâng đáy & xả cạn 100% (12V).
//   - Relay 5 (GPIO  3): Bơm 2 — Tưới mưa nhẹ từ trên (12V, béc thấp dưới cam).
//   - Khóa chéo phần mềm: 2 bơm KHÔNG BAO GIỜ chạy cùng lúc (an toàn nguồn 3A).
//   - Chọn chế độ tưới riêng cho G1/G2 (0=Tắt | 1=Mưa | 2=Thủy triều) ngay trên
//     Web điện thoại (lưu bền NVS) hoặc Telegram Bot qua 4G/5G.
// ============================================================================

#include "esp_camera.h"
#include <WiFi.h>
#include <WiFiClientSecure.h>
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
#define MODE_BTN_PIN      47   // Nút nhấn chuyển G1/G2 (INPUT_PULLUP <-> GND)

// 5 kênh Relay (4 kênh + 1 kênh rời, cắm jumper HIGH cho logic 3.3V)
#define RELAY_EBB_PIN     38   // Relay 1: Bơm 1 — Thủy triều (Ebb & Flow) 12V
#define RELAY_CIRC_PIN    39   // Relay 2: Quạt đối lưu nhẹ tán lá 12V
#define RELAY_FAN_PIN     40   // Relay 3: Quạt hút xả nhiệt/ẩm 12V
#define RELAY_LED_PIN     48   // Relay 4: Đèn LED thanh trắng 5000K-6500K 12V
#define RELAY_RAIN_PIN     3   // Relay 5 (module 1 kênh): Bơm 2 — Tưới mưa nhẹ 12V

const bool RELAY_ACTIVE_HIGH = true; // Đổi sang false nếu dùng relay kích LOW
const uint8_t RELAY_ON  = RELAY_ACTIVE_HIGH ? HIGH : LOW;
const uint8_t RELAY_OFF = RELAY_ACTIVE_HIGH ? LOW  : HIGH;

// --- CẤU HÌNH OLED 0.96" SSD1306 ---
#define SCREEN_W 128
#define SCREEN_H  64
#define OLED_ADDR 0x3C

// --- THÔNG SỐ HỆ THỐNG CỐ ĐỊNH ---
const unsigned long LED_FALLBACK_ON_MS      = 14UL * 3600UL * 1000UL;
const unsigned long LED_FALLBACK_OFF_MS     = 10UL * 3600UL * 1000UL;
const unsigned long CIRC_ON_MS              = 15UL * 60UL * 1000UL;
const unsigned long CIRC_OFF_MS             = 15UL * 60UL * 1000UL;
const unsigned long RAIN_MANUAL_MAX_MS      = 45000UL;   // Ngắt cứng bơm mưa 45 giây
const unsigned long EBB_MANUAL_MAX_MS       = 150000UL;  // Ngắt cứng bơm thủy triều 150 giây
const unsigned long SENSOR_INTERVAL_MS      = 2000UL;
const unsigned long SERVO_IDLE_MS           = 700UL;
const unsigned long BTN_DEBOUNCE_MS         = 50UL;
const unsigned long WIFI_CONNECT_TIMEOUT_MS = 20000UL;
const unsigned long WIFI_RECONNECT_EVERY_MS = 15000UL;
const unsigned long IP_BANNER_MS            = 6000UL;
const unsigned long TG_POLL_INTERVAL_MS     = 4000UL;
const unsigned long ALERT_COOLDOWN_MS       = 30UL * 60UL * 1000UL;
const unsigned long DHT_FAIL_ALERT_MS       = 30000UL;
const uint8_t       TDS_SAMPLES             = 15;

// Servo PWM bằng LEDC Timer 1 (tránh xung đột Camera Timer 0)
const ledc_timer_t   SERVO_TIMER   = LEDC_TIMER_1;
const ledc_channel_t SERVO_CHANNEL = LEDC_CHANNEL_2;
const uint32_t       SERVO_FREQ_HZ = 50;
const uint32_t       SERVO_MAX_DUTY = (1UL << 14); // 14-bit = 16384

// --- CẤU HÌNH ĐỘNG (CHỈNH TỪ ĐIỆN THOẠI & LƯU VÀO NVS) ---
// Chế độ tưới: 0 = Tắt tự động | 1 = Tưới mưa nhẹ (Top Rain) | 2 = Thủy triều (Ebb & Flow)
struct StationConfig {
  float airTempHigh;     // °C - bật quạt hút + mở mái 70°
  float airTempLow;      // °C - đóng mái khi <= ngưỡng này
  float g1HumHigh;       // %  - G1 xả ẩm khi > ngưỡng
  float g1HumLow;        // %
  float g2HumHigh;       // %  - G2 giữ thoáng tránh nấm
  float g2HumLow;        // %
  float waterTempWarn;   // °C - cảnh báo nước nóng
  int   ledStartHour;    // 0..23
  int   ledEndHour;      // 1..24
  int   g1WaterMode;     // 0=Tắt | 1=Tưới mưa | 2=Thủy triều
  int   g2WaterMode;     // 0=Tắt | 1=Tưới mưa | 2=Thủy triều
  int   rainSec;         // 1..45 giây tưới mưa mỗi nhịp
  int   rainHours;       // 1..72 giờ lặp lại tưới mưa
  int   ebbSec;          // 15..150 giây dâng nước thủy triều rồi xả
  int   ebbHours;        // 1..72 giờ lặp lại thủy triều
  int   postRainCircMin; // 0..30 phút quạt đối lưu làm ráo lá sau tưới mưa G2
  float tdsKFactor;      // 0.20..3.00 hệ số hiệu chuẩn TDS
  bool  tgAlerts;        // bật/tắt cảnh báo chủ động qua Telegram
};

StationConfig cfg;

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

int stage = 1;           // 1 = Ủ hạt (G1, ngày 1-3), 2 = Cây con (G2, ngày 4-14)
bool autoMode = true;    // true = Tự động, false = Thủ công
bool ebbState = false, rainState = false, circState = false, fanState = false, ledState = false;
bool waterHot = false;

int waterPulseMode = 0;  // 0 = không chạy nhịp tự động | 1 = Mưa | 2 = Thủy triều
unsigned long waterPulseEndAt = 0;
unsigned long lastWaterCycleStart = 0;
unsigned long pumpStartTime = 0;
unsigned long postRainCircUntil = 0;

float airTemp = 0.0, airHum = 0.0, waterTemp = 25.0;
int tdsPpm = 0;

int currentRoofAngle = -1;
bool servoActive = false;
unsigned long servoIdleAt = 0;

unsigned long lastSensorRead = 0;
unsigned long ledFallbackStart = 0;
unsigned long circCycleStart = 0;
unsigned long lastWifiCheck = 0;
unsigned long ipBannerUntil = 0;
String ipStr = "Offline";

bool rawBtnLast = HIGH, stableBtnState = HIGH;
unsigned long btnDebounceAt = 0;

// Telegram state
bool tgEnabled = false;
int64_t tgLastUpdateId = 0;
unsigned long lastTgPoll = 0;
unsigned long lastWaterAlertAt = 0;
unsigned long lastAirAlertAt = 0;
unsigned long lastDhtAlertAt = 0;
unsigned long dhtFailSince = 0;

// --- GIAO DIỆN WEB (DARK-EMERALD, TỐI ƯU ĐIỆN THOẠI + TƯỚI KÉP + CÀI ĐẶT NVS) ---
const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trạm Ươm Thủy Canh v2.2</title>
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
  button { padding:11px 8px; border:1px solid #2c3f35; border-radius:10px; font-size:12.8px; font-weight:700; cursor:pointer; background:#1f2e27; color:#fff; }
  button.on { background:#059669; border-color:#34d399; }
  button.ebb { background:#0f766e; border-color:#2dd4bf; }
  button.rain { background:#0369a1; border-color:#38bdf8; }
  button.warn { background:#b45309; border-color:#fbbf24; }
  details { max-width:480px; margin:12px auto 0; background:#16211c; border:1px solid #2c3f35; border-radius:10px; text-align:left; }
  summary { padding:10px 12px; font-weight:700; color:#34d399; cursor:pointer; font-size:13.5px; }
  .cfg { padding:0 12px 12px; display:grid; grid-template-columns:1fr 1fr; gap:8px; font-size:12px; }
  .cfg label { display:flex; flex-direction:column; gap:3px; color:#b7cbc0; }
  .cfg input[type=number], .cfg select { width:100%; box-sizing:border-box; padding:7px 8px; border-radius:7px; border:1px solid #355043; background:#0f1713; color:#eef6f1; font-size:12.8px; }
  .cfg-chk { grid-column:span 2; display:flex; align-items:center; gap:8px; color:#d5e5dc; margin-top:2px; }
  .cfg-btns { grid-column:span 2; display:grid; grid-template-columns:2fr 1fr; gap:8px; margin-top:4px; }
  #cfgMsg { grid-column:span 2; font-size:12px; color:#34d399; min-height:16px; text-align:center; }
  .foot { max-width:480px; margin:10px auto 0; font-size:11.5px; color:#93a89d; }
</style>
</head>
<body>
  <h2>🌱 TRẠM ƯƠM THỦY CANH v2.2</h2>
  <div class="sub">Thủy triều + Tưới mưa · <span id="clock">--:--</span> · <span id="ipTxt">--</span></div>
  <div class="cam-box"><img id="cam" alt="Ảnh buồng ươm"></div>
  <div class="alert" id="waterAlert">⚠ Cảnh báo: Nhiệt độ nước vượt ngưỡng — nguy cơ tụt oxy &amp; thối rễ!</div>

  <div class="grid">
    <div class="card"><div class="val" id="tAir">--°C</div><div class="lbl">Nhiệt không khí</div></div>
    <div class="card"><div class="val" id="hAir">--%</div><div class="lbl">Độ ẩm không khí</div></div>
    <div class="card"><div class="val" id="tWat">--°C</div><div class="lbl">Nhiệt nước (DS18B20)</div></div>
    <div class="card"><div class="val" id="tds">-- ppm</div><div class="lbl">Dinh dưỡng TDS</div></div>
  </div>

  <div class="btns">
    <button class="ebb"  onclick="sendCmd('EBB_NOW')">🌊 Thủy triều ngay</button>
    <button class="rain" onclick="sendCmd('RAIN_NOW')">🌧 Tưới mưa ngay</button>
    <button id="btnStage" onclick="sendCmd('STAGE')">Giai đoạn: G1</button>
    <button id="btnMode"  onclick="sendCmd('MODE')">Chế độ: TỰ ĐỘNG</button>
    <button id="btnEbb"   onclick="sendCmd('EBB')">Bơm thủy triều: TẮT</button>
    <button id="btnRain"  onclick="sendCmd('RAIN')">Bơm tưới mưa: TẮT</button>
    <button id="btnCirc"  onclick="sendCmd('CIRC')">Quạt đối lưu: TẮT</button>
    <button id="btnFan"   onclick="sendCmd('FAN')">Quạt hút &amp; Mái: TẮT</button>
    <button id="btnLed"   onclick="sendCmd('LED')" style="grid-column:span 2;">Đèn trắng: TẮT</button>
  </div>

  <details>
    <summary>⚙ Cài đặt tưới kép &amp; ngưỡng (lưu vào ESP32-S3)</summary>
    <div class="cfg">
      <label>Chế độ tưới G1
        <select id="g1Mode">
          <option value="0">Tắt tự động</option>
          <option value="1">Tưới mưa nhẹ</option>
          <option value="2">Thủy triều (Ebb)</option>
        </select>
      </label>
      <label>Chế độ tưới G2
        <select id="g2Mode">
          <option value="0">Tắt tự động</option>
          <option value="1">Tưới mưa nhẹ</option>
          <option value="2">Thủy triều (Ebb)</option>
        </select>
      </label>
      <label>Thủy triều (giây)<input id="ebbSec" type="number" step="5" min="15" max="150"></label>
      <label>Lặp thủy triều (giờ)<input id="ebbHr" type="number" step="1" min="1" max="72"></label>
      <label>Tưới mưa (giây)<input id="rainSec" type="number" step="1" min="1" max="45"></label>
      <label>Lặp tưới mưa (giờ)<input id="rainHr" type="number" step="1" min="1" max="72"></label>
      <label>Mở mái / Quạt (&deg;C)<input id="airHigh" type="number" step="0.5" min="18" max="40"></label>
      <label>Đóng mái (&deg;C)<input id="airLow" type="number" step="0.5" min="16" max="38"></label>
      <label>Cảnh báo nước (&deg;C)<input id="watWarn" type="number" step="0.5" min="20" max="35"></label>
      <label>Hệ số TDS (tdsK)<input id="tdsK" type="number" step="0.01" min="0.2" max="3.0"></label>
      <label>Giờ bật đèn (0-23)<input id="ledOn" type="number" step="1" min="0" max="23"></label>
      <label>Giờ tắt đèn (1-24)<input id="ledOff" type="number" step="1" min="1" max="24"></label>
      <label style="grid-column:span 2;">Quạt ráo lá sau tưới mưa G2 (phút)<input id="dryMin" type="number" step="1" min="0" max="30"></label>
      <div class="cfg-chk"><input id="tgAlert" type="checkbox"><label for="tgAlert" style="display:inline;margin:0;">Gửi cảnh báo nóng / lỗi cảm biến qua Telegram</label></div>
      <div class="cfg-btns">
        <button class="on" onclick="saveCfg()">💾 Lưu cài đặt</button>
        <button onclick="resetCfg()">↺ Mặc định</button>
      </div>
      <div id="cfgMsg"></div>
    </div>
  </details>

  <div class="foot">Khóa chéo: 2 bơm không chạy cùng lúc · Telegram: <span id="tgTxt">tắt</span></div>

<script>
  const camImg = document.getElementById('cam');
  let camTimer = null;
  let cfgLoaded = false;
  const MODE_NAMES = ['Tắt', 'Mưa', 'Triều'];

  function scheduleCam() {
    if (camTimer) clearTimeout(camTimer);
    camTimer = setTimeout(() => { camImg.src = '/capture?t=' + Date.now(); }, 1800);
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

  function fillCfg(c) {
    if (!c) return;
    document.getElementById('g1Mode').value = String(c.g1Mode);
    document.getElementById('g2Mode').value = String(c.g2Mode);
    document.getElementById('ebbSec').value = c.ebbSec;
    document.getElementById('ebbHr').value = c.ebbHr;
    document.getElementById('rainSec').value = c.rainSec;
    document.getElementById('rainHr').value = c.rainHr;
    document.getElementById('airHigh').value = c.airHigh;
    document.getElementById('airLow').value = c.airLow;
    document.getElementById('watWarn').value = c.watWarn;
    document.getElementById('tdsK').value = c.tdsK;
    document.getElementById('ledOn').value = c.ledOn;
    document.getElementById('ledOff').value = c.ledOff;
    document.getElementById('dryMin').value = c.dryMin;
    document.getElementById('tgAlert').checked = !!c.tgAlert;
  }

  function applyStatus(d) {
    document.getElementById('clock').innerText = d.time || '--:--';
    document.getElementById('ipTxt').innerText = d.ip || '';
    document.getElementById('tgTxt').innerText = d.tg ? 'sẵn sàng' : 'chưa cấu hình';
    document.getElementById('tAir').innerText = d.dhtOk ? (d.airTemp.toFixed(1) + '°C') : 'Lỗi DHT';
    document.getElementById('hAir').innerText = d.dhtOk ? (Math.round(d.airHum) + '%') : '--%';
    const tWatEl = document.getElementById('tWat');
    tWatEl.innerText = d.waterOk ? (d.waterTemp.toFixed(1) + '°C') : 'Chưa gắn';
    tWatEl.className = 'val' + (d.waterHot ? ' hot' : '');
    document.getElementById('tds').innerText = d.tds + ' ppm';
    document.getElementById('waterAlert').style.display = d.waterHot ? 'block' : 'none';

    const mIdx = (d.cfg ? (d.stage === 1 ? d.cfg.g1Mode : d.cfg.g2Mode) : 0);
    document.getElementById('btnStage').innerText = 'G' + d.stage + ' (' + (MODE_NAMES[mIdx] || '') + ')';
    const bMode = document.getElementById('btnMode');
    bMode.innerText = 'Chế độ: ' + (d.auto ? 'TỰ ĐỘNG' : 'THỦ CÔNG');
    bMode.className = d.auto ? 'on' : 'warn';

    setBtn('btnEbb',  'Bơm thủy triều', d.ebb, d.auto);
    setBtn('btnRain', 'Bơm tưới mưa',   d.rain, d.auto);
    setBtn('btnCirc', 'Quạt đối lưu',   d.circ, d.auto);
    setBtn('btnFan',  'Quạt hút & Mái', d.fan, d.auto);
    setBtn('btnLed',  'Đèn trắng',      d.led, d.auto);

    if (!cfgLoaded && d.cfg) {
      fillCfg(d.cfg);
      cfgLoaded = true;
    }
  }

  function showMsg(txt) {
    const el = document.getElementById('cfgMsg');
    el.innerText = txt;
    setTimeout(() => { el.innerText = ''; }, 3000);
  }

  function pollStatus() {
    fetch('/status').then(r => r.json()).then(applyStatus).catch(() => {});
  }
  function sendCmd(c) {
    fetch('/cmd?c=' + encodeURIComponent(c)).then(r => r.json()).then(applyStatus).catch(() => {});
  }
  function saveCfg() {
    const q = new URLSearchParams({
      g1Mode:  document.getElementById('g1Mode').value,
      g2Mode:  document.getElementById('g2Mode').value,
      ebbSec:  document.getElementById('ebbSec').value,
      ebbHr:   document.getElementById('ebbHr').value,
      rainSec: document.getElementById('rainSec').value,
      rainHr:  document.getElementById('rainHr').value,
      airHigh: document.getElementById('airHigh').value,
      airLow:  document.getElementById('airLow').value,
      watWarn: document.getElementById('watWarn').value,
      tdsK:    document.getElementById('tdsK').value,
      ledOn:   document.getElementById('ledOn').value,
      ledOff:  document.getElementById('ledOff').value,
      dryMin:  document.getElementById('dryMin').value,
      tgAlert: document.getElementById('tgAlert').checked ? '1' : '0'
    });
    fetch('/config?' + q.toString()).then(r => r.json()).then(d => {
      fillCfg(d.cfg);
      applyStatus(d);
      showMsg('✓ Đã lưu vào bộ nhớ ESP32-S3!');
    }).catch(() => showMsg('Lỗi lưu cài đặt'));
  }
  function resetCfg() {
    fetch('/config?reset=1').then(r => r.json()).then(d => {
      fillCfg(d.cfg);
      applyStatus(d);
      showMsg('Đã khôi phục mặc định');
    }).catch(() => {});
  }

  pollStatus();
  setInterval(pollStatus, 2000);
</script>
</body>
</html>
)rawliteral";

// --- QUẢN LÝ CẤU HÌNH NVS ---
void setDefaultConfig() {
  cfg.airTempHigh     = 26.5f;
  cfg.airTempLow      = 25.0f;
  cfg.g1HumHigh       = 90.0f;
  cfg.g1HumLow        = 84.0f;
  cfg.g2HumHigh       = 72.0f;
  cfg.g2HumLow        = 65.0f;
  cfg.waterTempWarn   = 26.0f;
  cfg.ledStartHour    = 6;
  cfg.ledEndHour      = 20;
  cfg.g1WaterMode     = 1;     // G1 mặc định: Tưới mưa nhẹ giữ ẩm mặt hạt
  cfg.g2WaterMode     = 2;     // G2 mặc định: Thủy triều (Ebb & Flow) kéo rễ dài cắm tháp
  cfg.rainSec         = 10;    // Tưới mưa 10 giây
  cfg.rainHours       = 12;    // Mỗi 12 giờ
  cfg.ebbSec          = 75;    // Thủy triều dâng 75 giây rồi xả cạn 100%
  cfg.ebbHours        = 12;    // Mỗi 12 giờ
  cfg.postRainCircMin = 5;     // Quạt đối lưu ráo lá 5 phút sau tưới mưa G2
  cfg.tdsKFactor      = 1.00f;
  cfg.tgAlerts        = true;
}

void clampConfig() {
  cfg.airTempHigh     = constrain(cfg.airTempHigh, 18.0f, 40.0f);
  cfg.airTempLow      = constrain(cfg.airTempLow, 16.0f, cfg.airTempHigh - 0.5f);
  cfg.g1HumHigh       = constrain(cfg.g1HumHigh, 50.0f, 99.0f);
  cfg.g1HumLow        = constrain(cfg.g1HumLow, 40.0f, cfg.g1HumHigh - 2.0f);
  cfg.g2HumHigh       = constrain(cfg.g2HumHigh, 45.0f, 95.0f);
  cfg.g2HumLow        = constrain(cfg.g2HumLow, 35.0f, cfg.g2HumHigh - 2.0f);
  cfg.waterTempWarn   = constrain(cfg.waterTempWarn, 20.0f, 35.0f);
  cfg.ledStartHour    = constrain(cfg.ledStartHour, 0, 23);
  cfg.ledEndHour      = constrain(cfg.ledEndHour, 1, 24);
  if (cfg.ledEndHour <= cfg.ledStartHour) cfg.ledEndHour = min(24, cfg.ledStartHour + 1);
  cfg.g1WaterMode     = constrain(cfg.g1WaterMode, 0, 2);
  cfg.g2WaterMode     = constrain(cfg.g2WaterMode, 0, 2);
  cfg.rainSec         = constrain(cfg.rainSec, 1, 45);
  cfg.rainHours       = constrain(cfg.rainHours, 1, 72);
  cfg.ebbSec          = constrain(cfg.ebbSec, 15, 150);
  cfg.ebbHours        = constrain(cfg.ebbHours, 1, 72);
  cfg.postRainCircMin = constrain(cfg.postRainCircMin, 0, 30);
  cfg.tdsKFactor      = constrain(cfg.tdsKFactor, 0.20f, 3.00f);
}

void loadConfig() {
  setDefaultConfig();
  cfg.airTempHigh     = prefs.getFloat("tHigh", cfg.airTempHigh);
  cfg.airTempLow      = prefs.getFloat("tLow", cfg.airTempLow);
  cfg.g1HumHigh       = prefs.getFloat("g1hH", cfg.g1HumHigh);
  cfg.g1HumLow        = prefs.getFloat("g1hL", cfg.g1HumLow);
  cfg.g2HumHigh       = prefs.getFloat("g2hH", cfg.g2HumHigh);
  cfg.g2HumLow        = prefs.getFloat("g2hL", cfg.g2HumLow);
  cfg.waterTempWarn   = prefs.getFloat("wWarn", cfg.waterTempWarn);
  cfg.ledStartHour    = prefs.getInt("ledOn", cfg.ledStartHour);
  cfg.ledEndHour      = prefs.getInt("ledOff", cfg.ledEndHour);
  cfg.g1WaterMode     = prefs.getInt("g1WMod", cfg.g1WaterMode);
  cfg.g2WaterMode     = prefs.getInt("g2WMod", cfg.g2WaterMode);
  cfg.rainSec         = prefs.getInt("rSec", cfg.rainSec);
  cfg.rainHours       = prefs.getInt("rHr", cfg.rainHours);
  cfg.ebbSec          = prefs.getInt("eSec", cfg.ebbSec);
  cfg.ebbHours        = prefs.getInt("eHr", cfg.ebbHours);
  cfg.postRainCircMin = prefs.getInt("dryMin", cfg.postRainCircMin);
  cfg.tdsKFactor      = prefs.getFloat("tdsK", cfg.tdsKFactor);
  cfg.tgAlerts        = prefs.getBool("tgAlr", cfg.tgAlerts);
  clampConfig();
}

void saveConfig() {
  clampConfig();
  prefs.putFloat("tHigh", cfg.airTempHigh);
  prefs.putFloat("tLow", cfg.airTempLow);
  prefs.putFloat("g1hH", cfg.g1HumHigh);
  prefs.putFloat("g1hL", cfg.g1HumLow);
  prefs.putFloat("g2hH", cfg.g2HumHigh);
  prefs.putFloat("g2hL", cfg.g2HumLow);
  prefs.putFloat("wWarn", cfg.waterTempWarn);
  prefs.putInt("ledOn", cfg.ledStartHour);
  prefs.putInt("ledOff", cfg.ledEndHour);
  prefs.putInt("g1WMod", cfg.g1WaterMode);
  prefs.putInt("g2WMod", cfg.g2WaterMode);
  prefs.putInt("rSec", cfg.rainSec);
  prefs.putInt("rHr", cfg.rainHours);
  prefs.putInt("eSec", cfg.ebbSec);
  prefs.putInt("eHr", cfg.ebbHours);
  prefs.putInt("dryMin", cfg.postRainCircMin);
  prefs.putFloat("tdsK", cfg.tdsKFactor);
  prefs.putBool("tgAlr", cfg.tgAlerts);
}

void saveStage() {
  prefs.putUChar("stage", (uint8_t)stage);
}

const char *waterModeName(int m) {
  if (m == 1) return "Tuoi mua";
  if (m == 2) return "Thuy trieu";
  return "Tat";
}

// --- KHÓA CHÉO AN TOÀN 2 BƠM (KHÔNG BAO GIỜ CHẠY CÙNG LÚC) ---
void setWaterPump(bool wantEbb, bool wantRain) {
  if (wantEbb && wantRain) wantRain = false;
  ebbState  = wantEbb;
  rainState = wantRain;
}

void applyOutputs() {
  digitalWrite(RELAY_EBB_PIN,  ebbState  ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_RAIN_PIN, rainState ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_CIRC_PIN, circState ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_FAN_PIN,  fanState  ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_LED_PIN,  ledState  ? RELAY_ON : RELAY_OFF);
}

void triggerWaterPulse(unsigned long now, int mode, int seconds) {
  if (mode == 1) {
    int sec = constrain(seconds, 1, (int)(RAIN_MANUAL_MAX_MS / 1000UL));
    setWaterPump(false, true);
    waterPulseMode = 1;
    pumpStartTime = now;
    waterPulseEndAt = now + (unsigned long)sec * 1000UL;
    lastWaterCycleStart = now;
    applyOutputs();
  } else if (mode == 2) {
    int sec = constrain(seconds, 1, (int)(EBB_MANUAL_MAX_MS / 1000UL));
    setWaterPump(true, false);
    waterPulseMode = 2;
    pumpStartTime = now;
    waterPulseEndAt = now + (unsigned long)sec * 1000UL;
    lastWaterCycleStart = now;
    applyOutputs();
  }
}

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
  uint32_t pulseUs = 500 + (uint32_t)((angle * 1900L) / 180L);
  uint32_t duty = (pulseUs * SERVO_MAX_DUTY) / 20000UL;
  ledc_set_duty(LEDC_LOW_SPEED_MODE, SERVO_CHANNEL, duty);
  ledc_update_duty(LEDC_LOW_SPEED_MODE, SERVO_CHANNEL);
  servoActive = true;
  servoIdleAt = now + SERVO_IDLE_MS;
}

void serviceServo(unsigned long now) {
  if (servoActive && (long)(now - servoIdleAt) >= 0) {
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
    return (tmInfo.tm_hour >= cfg.ledStartHour && tmInfo.tm_hour < cfg.ledEndHour);
  }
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
  float tds = (133.42f * v * v * v - 255.86f * v * v + 857.39f * v) * 0.5f * cfg.tdsKFactor;
  if (tds < 0.0f) tds = 0.0f;
  if (tds > 3000.0f) tds = 3000.0f;
  return (int)(tds + 0.5f);
}

void runAutoControl(unsigned long now) {
  // 1. Đèn LED trắng quang hợp (tắt ở G1, theo giờ NTP ở G2)
  ledState = shouldGrowLedBeOn(now);

  // 2. Quạt đối lưu tán lá: chạy xen kẽ giờ sáng G2 HOẶC làm ráo lá sau tưới mưa G2
  bool dryingAfterRain = (stage == 2 && postRainCircUntil != 0 && (long)(now - postRainCircUntil) < 0);
  if (dryingAfterRain) {
    circState = true;
  } else if (stage == 2 && ledState) {
    unsigned long elapsed = (now - circCycleStart) % (CIRC_ON_MS + CIRC_OFF_MS);
    circState = (elapsed < CIRC_ON_MS);
  } else {
    circState = false;
  }

  // 3. Quạt hút xả nhiệt/ẩm & Servo mở mái (Hysteresis + bảo vệ nước nóng)
  waterHot = (waterOk && waterTemp > cfg.waterTempWarn);
  float hHigh = (stage == 1) ? cfg.g1HumHigh : cfg.g2HumHigh;
  float hLow  = (stage == 1) ? cfg.g1HumLow  : cfg.g2HumLow;

  if ((dhtOk && (airTemp > cfg.airTempHigh || airHum > hHigh)) || waterHot) {
    fanState = true;
    setRoofAngle(70, now);
  } else if ((!dhtOk || (airTemp <= cfg.airTempLow && airHum <= hLow)) && !waterHot) {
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
  if (dhtOk) oled.printf("KK: %.1fC  Am: %d%%", airTemp, (int)airHum);
  else       oled.print("KK: LOI CAM BIEN DHT");

  oled.setCursor(0, 28);
  if (waterOk) oled.printf("Nuoc: %.1fC %s", waterTemp, waterHot ? "!NONG!" : "OK");
  else         oled.print("Nuoc: chua gan DS18");

  oled.setCursor(0, 41);
  oled.printf("TDS : %d ppm", tdsPpm);

  oled.drawLine(0, 52, 127, 52, SSD1306_WHITE);
  oled.setCursor(0, 55);
  oled.printf("E:%d R:%d C:%d F:%d L:%d",
              ebbState  ? 1 : 0,
              rainState ? 1 : 0,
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
  s += ",\"ebb\":" + String(ebbState ? "true" : "false");
  s += ",\"rain\":" + String(rainState ? "true" : "false");
  s += ",\"circ\":" + String(circState ? "true" : "false");
  s += ",\"fan\":" + String(fanState ? "true" : "false");
  s += ",\"led\":" + String(ledState ? "true" : "false");
  s += ",\"tg\":" + String(tgEnabled ? "true" : "false");
  s += ",\"time\":\"" + getClockText() + "\"";
  s += ",\"ip\":\"" + ipStr + "\"";
  s += ",\"cfg\":{";
  s += "\"g1Mode\":" + String(cfg.g1WaterMode);
  s += ",\"g2Mode\":" + String(cfg.g2WaterMode);
  s += ",\"rainSec\":" + String(cfg.rainSec);
  s += ",\"rainHr\":" + String(cfg.rainHours);
  s += ",\"ebbSec\":" + String(cfg.ebbSec);
  s += ",\"ebbHr\":" + String(cfg.ebbHours);
  s += ",\"airHigh\":" + String(cfg.airTempHigh, 1);
  s += ",\"airLow\":" + String(cfg.airTempLow, 1);
  s += ",\"watWarn\":" + String(cfg.waterTempWarn, 1);
  s += ",\"ledOn\":" + String(cfg.ledStartHour);
  s += ",\"ledOff\":" + String(cfg.ledEndHour);
  s += ",\"dryMin\":" + String(cfg.postRainCircMin);
  s += ",\"tdsK\":" + String(cfg.tdsKFactor, 2);
  s += ",\"tgAlert\":" + String(cfg.tgAlerts ? "true" : "false");
  s += "}}";
  return s;
}

String buildStatusText() {
  int curMode = (stage == 1) ? cfg.g1WaterMode : cfg.g2WaterMode;
  String t = "Tram uom thuy canh v2.2\n";
  t += "Gio: " + getClockText() + " | IP: " + ipStr + "\n";
  t += "Giai doan: G" + String(stage) + " | " + String(autoMode ? "AUTO" : "THU CONG") + "\n";
  t += "Kieu tuoi G" + String(stage) + ": " + String(waterModeName(curMode)) + "\n";
  if (dhtOk) t += "Khong khi: " + String(airTemp, 1) + "C | Am: " + String((int)airHum) + "%\n";
  else       t += "Khong khi: LOI DHT22!\n";
  if (waterOk) t += "Nuoc: " + String(waterTemp, 1) + "C" + (waterHot ? " (!NONG!)" : "") + "\n";
  else         t += "Nuoc: chua gan DS18B20\n";
  t += "TDS: " + String(tdsPpm) + " ppm\n";
  t += "Thuy trieu: " + String(ebbState ? "BAT" : "TAT");
  t += " | Mua: " + String(rainState ? "BAT" : "TAT") + "\n";
  t += "Quat doi luu: " + String(circState ? "BAT" : "TAT");
  t += " | Hut/Mai: " + String(fanState ? "MO" : "DONG");
  t += " | LED: " + String(ledState ? "BAT" : "TAT") + "\n";
  t += "Lich: G1=" + String(waterModeName(cfg.g1WaterMode)) + " | G2=" + String(waterModeName(cfg.g2WaterMode));
  return t;
}

// --- TELEGRAM BOT (KHÔNG CẦN THƯ VIỆN NGOÀI, CHẠY QUA 4G/5G) ---
String urlEncode(const String &src) {
  String out;
  out.reserve(src.length() * 2);
  const char *hex = "0123456789ABCDEF";
  for (size_t i = 0; i < src.length(); i++) {
    char c = src[i];
    if (isalnum((unsigned char)c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out += c;
    } else {
      out += '%';
      out += hex[(c >> 4) & 0x0F];
      out += hex[c & 0x0F];
    }
  }
  return out;
}

bool tgHttpGet(const String &path, String &bodyOut) {
  WiFiClientSecure client;
  client.setInsecure();
  client.setTimeout(3);
  if (!client.connect("api.telegram.org", 443)) return false;

  client.print(String("GET ") + path + " HTTP/1.1\r\n" +
               "Host: api.telegram.org\r\n" +
               "Connection: close\r\n\r\n");

  unsigned long start = millis();
  while (client.connected() && !client.available() && (millis() - start < 4000)) delay(10);
  while (client.connected()) {
    String line = client.readStringUntil('\n');
    if (line == "\r" || line.length() == 0) break;
  }
  bodyOut = client.readString();
  client.stop();
  return bodyOut.length() > 0;
}

void tgSendMessage(const String &text, bool withKeyboard = false) {
  if (!tgEnabled || WiFi.status() != WL_CONNECTED) return;
  String path = "/bot" + String(TG_BOT_TOKEN) + "/sendMessage?chat_id=" + String(TG_CHAT_ID) +
                "&text=" + urlEncode(text);
  if (withKeyboard) {
    String kb = "{\"keyboard\":[[\"/status\",\"/photo\"],[\"/ebb\",\"/rain\"],[\"/mode_ebb\",\"/mode_rain\"],[\"/g1\",\"/g2\",\"/auto\"]],\"resize_keyboard\":true}";
    path += "&reply_markup=" + urlEncode(kb);
  }
  String resp;
  tgHttpGet(path, resp);
}

bool tgSendPhoto(const String &caption) {
  if (!tgEnabled || !cameraOk || WiFi.status() != WL_CONNECTED) return false;
  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) return false;

  WiFiClientSecure client;
  client.setInsecure();
  client.setTimeout(5);
  bool ok = client.connect("api.telegram.org", 443);
  if (ok) {
    String boundary = "----HydroS3Boundary";
    String head = "--" + boundary + "\r\n"
                  "Content-Disposition: form-data; name=\"chat_id\"\r\n\r\n" + String(TG_CHAT_ID) + "\r\n"
                  "--" + boundary + "\r\n"
                  "Content-Disposition: form-data; name=\"caption\"\r\n\r\n" + caption + "\r\n"
                  "--" + boundary + "\r\n"
                  "Content-Disposition: form-data; name=\"photo\"; filename=\"plant.jpg\"\r\n"
                  "Content-Type: image/jpeg\r\n\r\n";
    String tail = "\r\n--" + boundary + "--\r\n";
    uint32_t totalLen = head.length() + fb->len + tail.length();

    client.print("POST /bot" + String(TG_BOT_TOKEN) + "/sendPhoto HTTP/1.1\r\n"
                 "Host: api.telegram.org\r\n"
                 "Content-Type: multipart/form-data; boundary=" + boundary + "\r\n"
                 "Content-Length: " + String(totalLen) + "\r\n"
                 "Connection: close\r\n\r\n");
    client.print(head);

    size_t sent = 0;
    while (sent < fb->len) {
      size_t chunk = min((size_t)1024, fb->len - sent);
      client.write(fb->buf + sent, chunk);
      sent += chunk;
    }
    client.print(tail);

    unsigned long start = millis();
    while (client.connected() && !client.available() && (millis() - start < 4000)) delay(10);
    String resp = client.readString();
    ok = (resp.indexOf("\"ok\":true") >= 0);
    client.stop();
  }
  esp_camera_fb_return(fb);
  return ok;
}

int64_t extractJsonInt64(const String &src, const char *key, int fromIdx) {
  String pat = String("\"") + key + "\":";
  int idx = src.indexOf(pat, fromIdx);
  if (idx < 0) return 0;
  idx += pat.length();
  while (idx < (int)src.length() && src[idx] == ' ') idx++;
  bool neg = false;
  if (idx < (int)src.length() && src[idx] == '-') { neg = true; idx++; }
  int64_t val = 0;
  while (idx < (int)src.length() && isdigit((unsigned char)src[idx])) {
    val = val * 10 + (src[idx] - '0');
    idx++;
  }
  return neg ? -val : val;
}

String extractJsonString(const String &src, const char *key, int fromIdx) {
  String pat = String("\"") + key + "\":\"";
  int idx = src.indexOf(pat, fromIdx);
  if (idx < 0) return "";
  idx += pat.length();
  int end = src.indexOf('"', idx);
  if (end < 0) return "";
  return src.substring(idx, end);
}

void setCurrentStageWaterMode(int newMode) {
  if (stage == 1) cfg.g1WaterMode = newMode;
  else            cfg.g2WaterMode = newMode;
  saveConfig();
}

void handleTelegramCommand(const String &rawCmd, unsigned long now) {
  String cmd = rawCmd;
  cmd.trim();
  int sp = cmd.indexOf(' ');
  if (sp > 0) cmd = cmd.substring(0, sp);
  int at = cmd.indexOf('@');
  if (at > 0) cmd = cmd.substring(0, at);
  cmd.toLowerCase();

  if (cmd == "/start" || cmd == "/help") {
    tgSendMessage(
      "Lenh dieu khien (v2.2 Tuoi Kep):\n"
      "/status - Xem nhiet am, nuoc, TDS\n"
      "/photo - Chup anh buong uom\n"
      "/ebb - Chay 1 nhip Thuy trieu\n"
      "/rain - Chay 1 nhip Tuoi mua\n"
      "/mode_ebb - Dat G hien tai = Thuy trieu\n"
      "/mode_rain - Dat G hien tai = Tuoi mua\n"
      "/mode_off - Tat tuoi tu dong G hien tai\n"
      "/g1 | /g2 - Chuyen giai doan\n"
      "/auto | /manual - Doi che do\n"
      "/led_on | /led_off (Manual)\n"
      "/fan_on | /fan_off (Manual)\n"
      "/circ_on | /circ_off (Manual)",
      true
    );
  } else if (cmd == "/status") {
    tgSendMessage(buildStatusText());
  } else if (cmd == "/photo") {
    if (!tgSendPhoto("G" + String(stage) + " | " + getClockText() + " | TDS " + String(tdsPpm) + " ppm")) {
      tgSendMessage("Loi chup hoac gui anh camera.");
    }
  } else if (cmd == "/ebb") {
    triggerWaterPulse(now, 2, cfg.ebbSec);
    updateOled(now);
    tgSendMessage("Da bat Thuy trieu (Ebb & Flow) " + String(cfg.ebbSec) + " giay.");
  } else if (cmd == "/rain") {
    triggerWaterPulse(now, 1, cfg.rainSec);
    updateOled(now);
    tgSendMessage("Da bat Tuoi mua nhe " + String(cfg.rainSec) + " giay.");
  } else if (cmd == "/mode_ebb") {
    setCurrentStageWaterMode(2);
    tgSendMessage("Da dat G" + String(stage) + " = Thuy trieu (luu NVS).");
  } else if (cmd == "/mode_rain") {
    setCurrentStageWaterMode(1);
    tgSendMessage("Da dat G" + String(stage) + " = Tuoi mua nhe (luu NVS).");
  } else if (cmd == "/mode_off") {
    setCurrentStageWaterMode(0);
    tgSendMessage("Da TAT tuoi tu dong cho G" + String(stage) + " (luu NVS).");
  } else if (cmd == "/g1") {
    stage = 1; saveStage();
    ledFallbackStart = now; circCycleStart = now; postRainCircUntil = 0;
    if (autoMode) runAutoControl(now);
    applyOutputs(); updateOled(now);
    tgSendMessage("Da chuyen G1 (" + String(waterModeName(cfg.g1WaterMode)) + ").");
  } else if (cmd == "/g2") {
    stage = 2; saveStage();
    ledFallbackStart = now; circCycleStart = now;
    if (autoMode) runAutoControl(now);
    applyOutputs(); updateOled(now);
    tgSendMessage("Da chuyen G2 (" + String(waterModeName(cfg.g2WaterMode)) + ").");
  } else if (cmd == "/auto") {
    autoMode = true;
    runAutoControl(now); applyOutputs(); updateOled(now);
    tgSendMessage("Da bat che do TU DONG.");
  } else if (cmd == "/manual") {
    autoMode = false;
    updateOled(now);
    tgSendMessage("Da chuyen sang THU CONG.");
  } else if (cmd == "/led_on" || cmd == "/led_off") {
    if (autoMode) { tgSendMessage("Hay gui /manual truoc khi bat/tat tay."); return; }
    ledState = (cmd == "/led_on");
    applyOutputs(); updateOled(now);
    tgSendMessage(ledState ? "Da BAT den trang." : "Da TAT den trang.");
  } else if (cmd == "/fan_on" || cmd == "/fan_off") {
    if (autoMode) { tgSendMessage("Hay gui /manual truoc khi bat/tat tay."); return; }
    fanState = (cmd == "/fan_on");
    setRoofAngle(fanState ? 70 : 0, now);
    applyOutputs(); updateOled(now);
    tgSendMessage(fanState ? "Da BAT quat hut & mo mai." : "Da TAT quat hut & dong mai.");
  } else if (cmd == "/circ_on" || cmd == "/circ_off") {
    if (autoMode) { tgSendMessage("Hay gui /manual truoc khi bat/tat tay."); return; }
    circState = (cmd == "/circ_on");
    applyOutputs(); updateOled(now);
    tgSendMessage(circState ? "Da BAT quat doi luu." : "Da TAT quat doi luu.");
  }
}

void pollTelegram(unsigned long now) {
  if (!tgEnabled || WiFi.status() != WL_CONNECTED || waterPulseMode != 0) return;
  if (now - lastTgPoll < TG_POLL_INTERVAL_MS) return;
  lastTgPoll = now;

  String path = "/bot" + String(TG_BOT_TOKEN) + "/getUpdates?offset=" + String((long long)(tgLastUpdateId + 1)) + "&limit=3&timeout=0";
  String resp;
  if (!tgHttpGet(path, resp)) return;

  String allowedChat = String(TG_CHAT_ID);
  int pos = 0;
  while (true) {
    int uidPos = resp.indexOf("\"update_id\":", pos);
    if (uidPos < 0) break;
    int64_t uid = extractJsonInt64(resp, "update_id", uidPos);
    if (uid > tgLastUpdateId) tgLastUpdateId = uid;

    int nextUidPos = resp.indexOf("\"update_id\":", uidPos + 12);
    String chunk = (nextUidPos > 0) ? resp.substring(uidPos, nextUidPos) : resp.substring(uidPos);

    int chatPos = chunk.indexOf("\"chat\":");
    if (chatPos >= 0) {
      int64_t chatId = extractJsonInt64(chunk, "id", chatPos);
      if (String((long long)chatId) == allowedChat) {
        String txt = extractJsonString(chunk, "text", chatPos);
        if (txt.length() > 0) handleTelegramCommand(txt, millis());
      }
    }
    if (nextUidPos < 0) break;
    pos = nextUidPos;
  }
}

void checkAlerts(unsigned long now) {
  if (!tgEnabled || !cfg.tgAlerts || WiFi.status() != WL_CONNECTED || waterPulseMode != 0) return;

  if (waterHot && (lastWaterAlertAt == 0 || now - lastWaterAlertAt >= ALERT_COOLDOWN_MS)) {
    lastWaterAlertAt = now;
    tgSendMessage("CANH BAO: Nhiet do nuoc " + String(waterTemp, 1) + "C (> " + String(cfg.waterTempWarn, 1) + "C)! Nguy co tut oxy & thoi re.");
  }
  if (dhtOk && airTemp > (cfg.airTempHigh + 3.5f) && (lastAirAlertAt == 0 || now - lastAirAlertAt >= ALERT_COOLDOWN_MS)) {
    lastAirAlertAt = now;
    tgSendMessage("CANH BAO: Buong uom qua nong " + String(airTemp, 1) + "C! Da bat quat hut & mo mai.");
  }
  if (!dhtOk) {
    if (dhtFailSince == 0) dhtFailSince = now;
    if ((now - dhtFailSince >= DHT_FAIL_ALERT_MS) && (lastDhtAlertAt == 0 || now - lastDhtAlertAt >= ALERT_COOLDOWN_MS)) {
      lastDhtAlertAt = now;
      tgSendMessage("CANH BAO: Mat tin hieu cam bien DHT22 hon 30 giay. Kiem tra day GPIO 2!");
    }
  } else {
    dhtFailSince = 0;
  }
}

// --- KHỞI TẠO CAMERA & WI-FI ---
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
    if (tgEnabled) {
      tgSendMessage("Tram uom thuy canh v2.2 da online!\nIP: " + ipStr + "\nhttp://" + String(MDNS_HOST) + ".local", true);
    }
  }
  ipBannerUntil = now + IP_BANNER_MS;
  updateOled(now);
}

void setup() {
  // Ngăn tất cả 5 relay nháy khi mới cấp điện
  digitalWrite(RELAY_EBB_PIN,  RELAY_OFF);
  digitalWrite(RELAY_RAIN_PIN, RELAY_OFF);
  digitalWrite(RELAY_CIRC_PIN, RELAY_OFF);
  digitalWrite(RELAY_FAN_PIN,  RELAY_OFF);
  digitalWrite(RELAY_LED_PIN,  RELAY_OFF);

  pinMode(RELAY_EBB_PIN,  OUTPUT);
  pinMode(RELAY_RAIN_PIN, OUTPUT);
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
    oled.setCursor(0, 14); oled.println("TRAM THUY CANH v2.2");
    oled.setCursor(0, 30); oled.println("Thuy trieu + Tuoi mua");
    oled.setCursor(0, 46); oled.println("Dang khoi dong...");
    oled.display();
  }

  prefs.begin("hydro_v2", false);
  uint8_t saved = prefs.getUChar("stage", 1);
  stage = (saved == 2) ? 2 : 1;
  loadConfig();

  tgEnabled = (strlen(TG_BOT_TOKEN) > 10 && strlen(TG_CHAT_ID) > 0);

  dht.begin();
  waterSensors.begin();
  setupServoPwm();
  initCamera();

  unsigned long now = millis();
  ledFallbackStart = now;
  circCycleStart = now;
  lastWaterCycleStart = now;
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
        if (stage == 1) postRainCircUntil = 0;
        if (autoMode) runAutoControl(t);
      } else if (c == "EBB_NOW") {
        triggerWaterPulse(t, 2, cfg.ebbSec);
      } else if (c == "RAIN_NOW") {
        triggerWaterPulse(t, 1, cfg.rainSec);
      } else if (!autoMode) {
        if (c == "EBB") {
          waterPulseMode = 0;
          setWaterPump(!ebbState, false);
          if (ebbState) pumpStartTime = t;
        } else if (c == "RAIN") {
          waterPulseMode = 0;
          setWaterPump(false, !rainState);
          if (rainState) pumpStartTime = t;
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
  server.on("/config", []() {
    unsigned long t = millis();
    if (server.hasArg("reset")) {
      setDefaultConfig();
    } else {
      if (server.hasArg("g1Mode"))  cfg.g1WaterMode     = server.arg("g1Mode").toInt();
      if (server.hasArg("g2Mode"))  cfg.g2WaterMode     = server.arg("g2Mode").toInt();
      if (server.hasArg("ebbSec"))  cfg.ebbSec          = server.arg("ebbSec").toInt();
      if (server.hasArg("ebbHr"))   cfg.ebbHours        = server.arg("ebbHr").toInt();
      if (server.hasArg("rainSec")) cfg.rainSec         = server.arg("rainSec").toInt();
      if (server.hasArg("rainHr"))  cfg.rainHours       = server.arg("rainHr").toInt();
      if (server.hasArg("airHigh")) cfg.airTempHigh     = server.arg("airHigh").toFloat();
      if (server.hasArg("airLow"))  cfg.airTempLow      = server.arg("airLow").toFloat();
      if (server.hasArg("watWarn")) cfg.waterTempWarn   = server.arg("watWarn").toFloat();
      if (server.hasArg("tdsK"))    cfg.tdsKFactor      = server.arg("tdsK").toFloat();
      if (server.hasArg("ledOn"))   cfg.ledStartHour    = server.arg("ledOn").toInt();
      if (server.hasArg("ledOff"))  cfg.ledEndHour      = server.arg("ledOff").toInt();
      if (server.hasArg("dryMin"))  cfg.postRainCircMin = server.arg("dryMin").toInt();
      if (server.hasArg("tgAlert")) cfg.tgAlerts        = (server.arg("tgAlert") == "1");
    }
    saveConfig();
    if (autoMode) runAutoControl(t);
    applyOutputs();
    updateOled(t);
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
      if (stage == 1) postRainCircUntil = 0;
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
    checkAlerts(now);
  }

  // Quản lý nhịp tưới kép (Thủy triều / Tưới mưa) & khóa an toàn thủ công
  if (waterPulseMode != 0 && (long)(now - waterPulseEndAt) >= 0) {
    int finishedMode = waterPulseMode;
    waterPulseMode = 0;
    setWaterPump(false, false);
    if (finishedMode == 1 && stage == 2 && cfg.postRainCircMin > 0) {
      postRainCircUntil = now + (unsigned long)cfg.postRainCircMin * 60000UL;
      if (autoMode) circState = true;
    }
    applyOutputs();
    updateOled(now);
  } else if (autoMode && waterPulseMode == 0 && !ebbState && !rainState) {
    int wMode = (stage == 1) ? cfg.g1WaterMode : cfg.g2WaterMode;
    if (wMode == 1) {
      unsigned long intervalMs = (unsigned long)cfg.rainHours * 3600UL * 1000UL;
      if (now - lastWaterCycleStart >= intervalMs) {
        triggerWaterPulse(now, 1, cfg.rainSec);
        updateOled(now);
      }
    } else if (wMode == 2) {
      unsigned long intervalMs = (unsigned long)cfg.ebbHours * 3600UL * 1000UL;
      if (now - lastWaterCycleStart >= intervalMs) {
        triggerWaterPulse(now, 2, cfg.ebbSec);
        updateOled(now);
      }
    }
  } else if (!autoMode && waterPulseMode == 0) {
    if (rainState && (now - pumpStartTime >= RAIN_MANUAL_MAX_MS)) {
      setWaterPump(false, false);
      applyOutputs(); updateOled(now);
    } else if (ebbState && (now - pumpStartTime >= EBB_MANUAL_MAX_MS)) {
      setWaterPump(false, false);
      applyOutputs(); updateOled(now);
    }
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

  // Poll Telegram Bot (tạm dừng khi đang chạy nhịp tưới để không trễ ngắt bơm)
  pollTelegram(now);
}
