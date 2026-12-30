# 03. Hướng dẫn nạp Firmware & Hiệu chuẩn — Bản v2 (ESP32-S3-CAM)

Chỉ còn **1 file code duy nhất**: [firmware/esp32_s3_hydroponic_station/esp32_s3_hydroponic_station.ino](../firmware/esp32_s3_hydroponic_station/esp32_s3_hydroponic_station.ino)

## 1. Cấu hình Arduino IDE & thư viện

- Cài gói board **`esp32`** by Espressif Systems (`https://espressif.github.io/arduino-esp32/package_esp32_index.json`).
- **Thiết lập Board (rất quan trọng để dùng đủ 8MB PSRAM):**
  - Board: **`ESP32S3 Dev Module`**
  - Flash Size: **`16MB (128Mb)`** · PSRAM: **`OPI PSRAM`**
  - USB CDC On Boot: **`Enabled`** *(nếu muốn xem Serial Monitor qua USB-C)*
- **Cài 5 thư viện từ Library Manager:**
  1. `DHT sensor library` (Adafruit) + `Adafruit Unified Sensor`
  2. `OneWire`
  3. `DallasTemperature`
  4. `Adafruit GFX Library`
  5. `Adafruit SSD1306`

## 2. Cấu hình Wi-Fi & nạp code

1. Sao chép `firmware/esp32_s3_hydroponic_station/secrets.example.h` → **`secrets.h`** *(đã nằm trong `.gitignore`)* và điền Wi-Fi **`2.4 GHz`**.
2. **Rút dây `5V` ngoài** ra khỏi mạch, cắm cáp **USB-C** trực tiếp vào ESP32-S3-CAM và bấm **Upload**.
3. Cắm lại nguồn `5.0V` (LM2596). Khi kết nối Wi-Fi thành công, màn hình **OLED** hiện địa chỉ IP trong 6 giây và đồng bộ giờ thật Việt Nam (**NTP UTC+7**).
4. Mở trình duyệt điện thoại cùng mạng Wi-Fi truy cập: **`http://uom-mam.local`** *(hoặc IP hiện trên OLED)*.

## 3. Hiệu chuẩn cảm biến TDS (`TDS_K_FACTOR`)

1. Nhúng đầu dò TDS ESP32-S3 (cùng đầu dò nhiệt độ nước `DS18B20`) và **bút đo TDS cầm tay** vào chung một cốc nước dinh dưỡng đã khuấy đều.
2. Tính hệ số mới: `TDS_K_FACTOR_mới = TDS_K_FACTOR_cũ × (PPM_bút_đo / PPM_OLED)`.
3. Cập nhật `const float TDS_K_FACTOR = ...;` trong `.ino` rồi nạp lại.

## 4. Các ngưỡng tự động chính (chỉnh ở đầu file `.ino`)

| Hằng số | Mặc định | Ý nghĩa |
| --- | :---: | --- |
| `AIR_TEMP_HIGH / LOW` | `26.5 / 25.0°C` | Mở mái `70°` + quạt hút xả nhiệt |
| `G1_HUM_HIGH / LOW` | `90 / 84%` | Giữ ẩm giai đoạn ủ hạt (nước sạch) |
| `G2_HUM_HIGH / LOW` | `70 / 65%` | Giữ thoáng giai đoạn cây con (chống nấm & tipburn) |
| `WATER_TEMP_WARN` | `26.0°C` | Cảnh báo nước nóng & tự mở quạt/mái xả nhiệt |
| `LED_START_HOUR / END_HOUR` | `06:00 – 20:00` | Bật đèn LED trắng `14h/ngày` theo giờ NTP |
| `EBB_G1_INTERVAL_MS` | `24 giờ` | G1 bơm nước sạch `90s`/lần |
| `EBB_G2_INTERVAL_MS` | `12 giờ` | G2 bơm dinh dưỡng loãng `200–400 ppm` `90s`/lần |
| `CIRC_ON_MS / OFF_MS` | `15p / 15p` | Quạt đối lưu tán lá trong giờ bật đèn ở G2 |
| `RELAY_ACTIVE_HIGH` | `true` | Đổi `false` nếu dùng module Relay kích `LOW` |
