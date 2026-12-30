#include "esp_camera.h"
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include "secrets.h" // Sao chép từ secrets.example.h trước khi nạp

// --- CHÂN CAMERA CHO BOARD AI-THINKER ESP32-CAM ---
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22
#define FLASH_LED_PIN      4

// --- HẰNG SỐ AN TOÀN & KẾT NỐI ---
const unsigned long WIFI_CONNECT_TIMEOUT_MS = 20000UL;
const unsigned long WIFI_RECONNECT_EVERY_MS = 15000UL;
const unsigned long FLASH_AUTO_OFF_MS       = 120000UL; // Tự tắt đèn Flash sau 2 phút tránh nóng
const size_t MAX_UART_LEN                   = 128;

WebServer server(80);
String latestData = "0.0,0,0,1,1,0,0,0,0,H";
String uartLine = "";
bool cameraOk = false;
bool flashState = false;
unsigned long flashOnSince = 0;
bool wifiServicesStarted = false;
unsigned long lastWifiCheck = 0;

const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trạm Ươm Mầm Thông Minh</title>
<style>
  body { font-family: Arial, sans-serif; background:#121816; color:#eef5f0; margin:0; padding:12px; text-align:center; }
  h2 { color:#4ade80; margin:6px 0 12px; font-size:20px; }
  .cam-box { max-width:480px; margin:0 auto 12px; border-radius:12px; overflow:hidden; border:2px solid #2d3e36; background:#000; min-height:180px; display:flex; align-items:center; justify-content:center; }
  img { width:100%; display:block; }
  .grid { display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; max-width:480px; margin:0 auto 12px; }
  .card { background:#1e2924; padding:10px 6px; border-radius:10px; }
  .val { font-size:20px; font-weight:bold; color:#4ade80; }
  .lbl { font-size:12px; color:#9ca3af; margin-top:4px; }
  .btns { display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; max-width:480px; margin:0 auto; }
  button { padding:12px; border:none; border-radius:10px; font-size:14px; font-weight:bold; cursor:pointer; background:#26352e; color:#fff; }
  button.on { background:#16a34a; }
  button.warn { background:#d97706; }
  .note { max-width:480px; margin:10px auto 0; font-size:12px; color:#9ca3af; }
</style>
</head>
<body>
  <h2>🌱 TRẠM ƯƠM MẦM TỰ ĐỘNG</h2>
  <div class="cam-box"><img id="cam" alt="Ảnh buồng ươm"></div>

  <div class="grid">
    <div class="card"><div class="val" id="t">--°C</div><div class="lbl">Nhiệt độ</div></div>
    <div class="card"><div class="val" id="h">--%</div><div class="lbl">Ẩm không khí</div></div>
    <div class="card"><div class="val" id="s">--</div><div class="lbl" id="sLbl">Dinh dưỡng TDS</div></div>
  </div>

  <div class="btns">
    <button id="btnStage" onclick="sendCmd('STAGE')">Giai đoạn: G1</button>
    <button id="btnMode" onclick="sendCmd('MODE')">Chế độ: AUTO</button>
    <button id="btnMist" onclick="sendCmd('MIST')">Tưới ngấm đáy: TẮT</button>
    <button id="btnHeat" onclick="sendCmd('HEAT')">Tấm sưởi: TẮT</button>
    <button id="btnFan"  onclick="sendCmd('FAN')">Quạt & Mái: ĐÓNG</button>
    <button id="btnLed"  onclick="sendCmd('LED')">Đèn cây: TẮT</button>
    <button id="btnFlash" style="grid-column: span 2;" onclick="toggleFlash()">🔦 Đèn Flash soi hạt: TẮT</button>
  </div>
  <div class="note">Đèn Flash tự tắt sau 2 phút để tránh nóng module camera.</div>

<script>
  const camImg = document.getElementById('cam');
  let camTimer = null;

  function scheduleNextFrame() {
    if (camTimer) clearTimeout(camTimer);
    camTimer = setTimeout(loadNextFrame, 1500);
  }

  function loadNextFrame() {
    camImg.src = '/capture?t=' + Date.now();
  }

  camImg.onload = scheduleNextFrame;
  camImg.onerror = scheduleNextFrame;
  loadNextFrame();

  function updateUI(csv) {
    const p = csv.trim().split(',');
    if (p.length < 9) return;
    const isHydro = (p.length >= 10 && p[9].trim() === 'H');

    document.getElementById('t').innerText = p[0] + '°C';
    document.getElementById('h').innerText = p[1] + '%';
    document.getElementById('s').innerText = isHydro ? (p[2] + ' ppm') : (p[2] + '%');
    document.getElementById('sLbl').innerText = isHydro ? 'Dinh dưỡng TDS' : 'Độ ẩm đất';

    document.getElementById('btnStage').innerText = isHydro
      ? ('Giai đoạn: ' + (p[3] === '1' ? 'G1 (Ủ hạt 1-4d)' : 'G2 (Cây con 5-21d)'))
      : ('Giai đoạn: ' + (p[3] === '1' ? 'G1 (Ủ hạt)' : 'G2 (Cây non)'));

    const isAuto = (p[4] === '1');
    const bMode = document.getElementById('btnMode');
    bMode.innerText = 'Chế độ: ' + (isAuto ? 'TỰ ĐỘNG' : 'THỦ CÔNG');
    bMode.className = isAuto ? 'on' : 'warn';

    setBtn('btnMist', isHydro ? 'Tưới ngấm đáy' : 'Phun sương', p[5] === '1', isAuto);
    setBtn('btnHeat', 'Tấm sưởi',   p[6] === '1', isAuto);
    setBtn('btnFan',  'Quạt & Mái', p[7] === '1', isAuto);
    setBtn('btnLed',  'Đèn cây',    p[8] === '1', isAuto);
  }

  function setBtn(id, name, state, disabled) {
    const el = document.getElementById(id);
    el.innerText = name + ': ' + (state ? 'BẬT' : 'TẮT');
    el.className = state ? 'on' : '';
    el.style.opacity = disabled ? '0.6' : '1';
  }

  function pollStatus() {
    fetch('/status').then(r => r.text()).then(updateUI).catch(() => {});
  }

  function sendCmd(c) {
    fetch('/cmd?c=' + encodeURIComponent(c))
      .then(r => r.text())
      .then(updateUI)
      .then(() => setTimeout(pollStatus, 300))
      .catch(() => {});
  }

  function toggleFlash() {
    fetch('/flash').then(r => r.text()).then(st => {
      const el = document.getElementById('btnFlash');
      const isOn = (st.trim() === '1');
      el.innerText = '🔦 Đèn Flash soi hạt: ' + (isOn ? 'BẬT' : 'TẮT');
      el.className = isOn ? 'warn' : '';
    }).catch(() => {});
  }

  pollStatus();
  setInterval(pollStatus, 2000);
</script>
</body>
</html>
)rawliteral";

void setFlash(bool on) {
  flashState = on;
  digitalWrite(FLASH_LED_PIN, on ? HIGH : LOW);
  if (on) {
    flashOnSince = millis();
  }
}

void onWifiConnected() {
  if (!wifiServicesStarted) {
    wifiServicesStarted = true;
    MDNS.begin(MDNS_HOST);
  }
  // Gửi địa chỉ IP sang Arduino Uno để hiển thị 5 giây trên LCD 1602
  Serial.print("IP,");
  Serial.println(WiFi.localIP().toString());
}

void handleCapture() {
  if (!cameraOk) {
    server.send(503, "text/plain", "Camera not initialized");
    return;
  }
  camera_fb_t * fb = esp_camera_fb_get();
  if (!fb) {
    server.send(500, "text/plain", "Camera capture failed");
    return;
  }
  server.sendHeader("Cache-Control", "no-store, no-cache, must-revalidate");
  server.sendHeader("Content-Disposition", "inline; filename=capture.jpg");
  server.send_P(200, "image/jpeg", (const char *)fb->buf, fb->len);
  esp_camera_fb_return(fb);
}

void setup() {
  Serial.begin(9600);
  pinMode(FLASH_LED_PIN, OUTPUT);
  digitalWrite(FLASH_LED_PIN, LOW);

  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;

  if (psramFound()) {
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 12;
    config.fb_count = 2;
  } else {
    config.frame_size = FRAMESIZE_CIF;
    config.jpeg_quality = 14;
    config.fb_count = 1;
  }

  esp_err_t err = esp_camera_init(&config);
  cameraOk = (err == ESP_OK);

  WiFi.mode(WIFI_STA);
  WiFi.setHostname(MDNS_HOST);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startAttempt = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - startAttempt < WIFI_CONNECT_TIMEOUT_MS)) {
    delay(500);
  }

  if (WiFi.status() == WL_CONNECTED) {
    // Nháy Flash 2 lần báo đã kết nối Wi-Fi
    for (int i = 0; i < 2; i++) {
      digitalWrite(FLASH_LED_PIN, HIGH); delay(100);
      digitalWrite(FLASH_LED_PIN, LOW);  delay(100);
    }
    onWifiConnected();
  }

  server.on("/", []() { server.send_P(200, "text/html", INDEX_HTML); });
  server.on("/capture", handleCapture);
  server.on("/status", []() { server.send(200, "text/plain", latestData); });
  server.on("/cmd", []() {
    if (server.hasArg("c")) {
      String cmd = server.arg("c");
      cmd.trim();
      if (cmd == "MODE" || cmd == "STAGE" || cmd == "MIST" ||
          cmd == "HEAT" || cmd == "FAN"   || cmd == "LED") {
        Serial.print("CMD:");
        Serial.println(cmd);
      }
    }
    server.send(200, "text/plain", latestData);
  });
  server.on("/flash", []() {
    setFlash(!flashState);
    server.send(200, "text/plain", flashState ? "1" : "0");
  });

  server.begin();
}

void loop() {
  unsigned long now = millis();
  server.handleClient();

  // Tự động tắt đèn Flash sau 2 phút để tránh quá nhiệt
  if (flashState && (now - flashOnSince >= FLASH_AUTO_OFF_MS)) {
    setFlash(false);
  }

  // Kiểm tra và tự kết nối lại Wi-Fi nếu bị rớt mạng
  if (now - lastWifiCheck >= WIFI_RECONNECT_EVERY_MS) {
    lastWifiCheck = now;
    if (WiFi.status() != WL_CONNECTED) {
      WiFi.reconnect();
    } else if (!wifiServicesStarted) {
      onWifiConnected();
    }
  }

  // Nhận gói dữ liệu DATA,... từ Arduino Uno
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      uartLine.trim();
      if (uartLine.startsWith("DATA,")) {
        latestData = uartLine.substring(5);
      }
      uartLine = "";
    } else if (uartLine.length() < MAX_UART_LEN) {
      uartLine += c;
    } else {
      uartLine = "";
    }
  }
}
