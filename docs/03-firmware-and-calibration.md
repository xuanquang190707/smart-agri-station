# 03. Hướng dẫn nạp Firmware, Cài đặt Web & Telegram Bot — Bản v2.2 (Tưới Kép)

Chỉ còn **1 file code duy nhất**: [firmware/esp32_s3_hydroponic_station/esp32_s3_hydroponic_station.ino](../firmware/esp32_s3_hydroponic_station/esp32_s3_hydroponic_station.ino)

## 1. Cấu hình Arduino IDE & thư viện

- Cài gói board **`esp32`** by Espressif Systems (`https://espressif.github.io/arduino-esp32/package_esp32_index.json`).
- **Thiết lập Board (bắt buộc để dùng đủ 8MB PSRAM):**
  - Board: **`ESP32S3 Dev Module`**
  - Flash Size: **`16MB (128Mb)`** · PSRAM: **`OPI PSRAM`**
  - USB CDC On Boot: **`Enabled`** *(nếu muốn xem Serial Monitor qua USB-C)*
- **Cài 5 thư viện từ Library Manager** *(Telegram dùng sẵn `WiFiClientSecure` tích hợp, không cần cài thêm)*:
  1. `DHT sensor library` (Adafruit) + `Adafruit Unified Sensor`
  2. `OneWire`
  3. `DallasTemperature`
  4. `Adafruit GFX Library`
  5. `Adafruit SSD1306`

## 2. Cấu hình Wi-Fi, Telegram Bot (tùy chọn 4G/5G) & nạp code

1. Sao chép `firmware/esp32_s3_hydroponic_station/secrets.example.h` → **`secrets.h`** *(đã nằm trong `.gitignore`)* và điền Wi-Fi **`2.4 GHz`**.
2. **Nếu muốn theo dõi & điều khiển qua 4G/5G bằng Telegram Bot** *(miễn phí 100% — để trống `""` nếu chỉ dùng Web nội bộ)*:
   - Mở Telegram tìm **`@BotFather`** → gửi `/newbot` → đặt tên bot → copy mã **HTTP API Token** dán vào `#define TG_BOT_TOKEN "..."`.
   - Mở bot mới tạo và bấm **`Start`** (bắt buộc để bot có quyền gửi tin cho bạn).
   - Tìm **`@userinfobot`** → copy dòng **`Id:`** (chỉ là số) dán vào `#define TG_CHAT_ID "..."`.
3. **Rút dây `5V` ngoài** ra khỏi mạch, cắm cáp **USB-C** trực tiếp vào ESP32-S3-CAM và bấm **Upload**.
4. Cắm lại nguồn `5.0V` (LM2596). Khi vào Wi-Fi thành công, màn hình **OLED** hiện địa chỉ IP trong 6 giây và đồng bộ giờ thật Việt Nam (**NTP UTC+7**).

## 3. Sử dụng trên điện thoại (2 cách song song)

### Cách A — WebApp nội bộ (cùng mạng Wi-Fi nhà)
Mở trình duyệt truy cập **`http://uom-mam.local`** *(hoặc địa chỉ IP hiện trên OLED)*.
- Xem ảnh chụp camera trực tiếp, nhiệt ẩm không khí, nhiệt nước `DS18B20`, `TDS ppm`.
- Bấm **`🌊 Thủy triều ngay`** hoặc **`🌧 Tưới mưa ngay`** bất cứ lúc nào (tự khóa chéo, không bao giờ bật 2 bơm cùng lúc).
- Mở mục **`⚙ Cài đặt tưới kép & ngưỡng (lưu vào ESP32-S3)`** để chọn **Chế độ tưới riêng cho G1 / G2** (`Tắt` / `Tưới mưa nhẹ` / `Thủy triều Ebb & Flow`), chỉnh **số giây & chu kỳ** từng kiểu, ngưỡng mở/đóng mái, cảnh báo nước nóng, giờ bật/tắt LED, thời gian quạt ráo lá, **hệ số hiệu chuẩn `tdsK`** và cảnh báo Telegram → bấm **`💾 Lưu cài đặt`** (lưu bền trong NVS).

### Cách B — Telegram Bot (từ xa qua 4G/5G)
Chỉ tài khoản khớp `TG_CHAT_ID` mới điều khiển được trạm:
- `/status` — xem toàn bộ nhiệt độ, độ ẩm, nhiệt nước, TDS, chế độ tưới & trạng thái 5 relay.
- `/photo` — chụp & gửi ảnh camera buồng ươm trực tiếp về khung chat.
- `/ebb` · `/rain` — chạy ngay 1 nhịp Thủy triều / Tưới mưa nhẹ.
- `/mode_ebb` · `/mode_rain` · `/mode_off` — đổi chế độ tưới tự động của giai đoạn hiện tại (lưu bền NVS).
- `/g1` · `/g2` — chuyển giai đoạn (tự lưu NVS).
- `/auto` · `/manual` — chuyển chế độ tự động / thủ công.
- `/led_on`, `/led_off`, `/fan_on`, `/fan_off`, `/circ_on`, `/circ_off` — điều khiển riêng khi ở `/manual`.
- **Cảnh báo chủ động** *(mỗi 30 phút tối đa 1 lần)* khi nước nóng `>26°C`, không khí quá nóng hoặc mất tín hiệu `DHT22 >30s`.

## 4. Hiệu chuẩn cảm biến TDS trực tiếp trên điện thoại

1. Nhúng đầu dò TDS ESP32-S3 (cùng `DS18B20`) và **bút đo TDS cầm tay** vào chung một cốc nước dinh dưỡng đã khuấy đều.
2. Tính: `tdsK_mới = tdsK_cũ × (PPM_bút_đo / PPM_trên_OLED)`.
3. Nhập số **`tdsK_mới`** vào mục **`⚙ Cài đặt tham số`** ngay trên Web điện thoại → bấm **`💾 Lưu cài đặt`** (không cần cắm máy tính nạp lại code!).

## 5. Tham số mặc định (chỉnh được hết trên Web điện thoại)

| Tham số (Web / NVS) | Mặc định | Ý nghĩa |
| --- | :---: | --- |
| `airHigh / airLow` | `26.5 / 25.0°C` | Mở mái `70°` + quạt hút xả nhiệt |
| `watWarn` | `26.0°C` | Cảnh báo nước nóng & tự mở quạt/mái xả nhiệt |
| `ledOn / ledOff` | `06:00 – 20:00` | Bật đèn LED trắng `14h/ngày` theo giờ NTP |
| `g1Mode / g2Mode` | `Mưa / Triều` | Chọn `Tắt`, `Tưới mưa nhẹ` hoặc `Thủy triều` riêng cho G1/G2 |
| `ebbSec / ebbHr` | `75s / 12h` | Thời gian dâng nước Thủy triều rồi xả cạn 100% |
| `rainSec / rainHr` | `10s / 12h` | Thời gian Tưới mưa nhẹ (4 béc thấp dưới cam/LED) |
| `dryMin` | `5 phút` | Quạt đối lưu tự bật sau mỗi nhịp tưới mưa G2 làm ráo lá |
| `tdsK` | `1.00` | Hệ số hiệu chuẩn cảm biến TDS |
| `tgAlert` | `Bật` | Gửi cảnh báo chủ động qua Telegram |
