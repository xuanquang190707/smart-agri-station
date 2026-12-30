# 03. Hướng dẫn nạp Firmware & Hiệu chuẩn

## 1. Phần mềm & thư viện cần cài (Arduino IDE)

### Cho Arduino Uno R3
- Board: `Arduino Uno`
- Cài từ **Library Manager**:
  1. `DHT sensor library` (by Adafruit) — kèm `Adafruit Unified Sensor` nếu được hỏi
  2. `LiquidCrystal I2C` (thường dùng bản Frank de Brabander)
  3. `Servo` (thường có sẵn)
- Thư viện có sẵn trong core Arduino AVR: `Wire`, `SoftwareSerial`, `EEPROM`.

### Cho ESP32-CAM (AI-Thinker)
- Thêm URL board ESP32 vào **Preferences → Additional boards manager URLs** (nếu chưa có):
  `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
- Cài gói `esp32` by Espressif Systems trong **Boards Manager**.
- Chọn board: **`AI Thinker ESP32-CAM`** (có sẵn `esp_camera.h`, `WiFi.h`, `WebServer.h`, `ESPmDNS.h`).

---

## 2. Nạp code Arduino Uno R3 (chọn 1 trong 2 bản)

1. **Rút dây nguồn `5V` ngoài** ra khỏi chân `5V` của Arduino (nếu đang lắp mạch).
2. Chọn **1 trong 2 sketch** phù hợp với mô hình bạn đang lắp:
   - **Bản Ươm Thủy Canh *(Khuyên dùng)*:** [firmware/arduino_uno_hydroponic/arduino_uno_hydroponic.ino](../firmware/arduino_uno_hydroponic/arduino_uno_hydroponic.ino) — dùng **Ebb & Flow + cảm biến TDS (`A0`)**, G1 (Ngày 1–4) & G2 (Ngày 5–21 tắt sưởi).
   - **Bản Bầu Đất:** [firmware/arduino_uno_soil/arduino_uno_soil.ino](../firmware/arduino_uno_soil/arduino_uno_soil.ino) — dùng **Phun sương + cảm biến độ ẩm đất điện dung (`A0`)**.
3. Chọn đúng Board `Arduino Uno` và cổng `COM` rồi bấm **Upload**.
4. Nếu màn hình LCD 1602 chỉ sáng đèn nền mà không hiện chữ:
   - Xoay nhẹ biến trở xanh phía sau module I2C để chỉnh độ tương phản.
   - Hoặc thử đổi địa chỉ I2C từ `0x27` sang `0x3F` trong code.

---

## 3. Cấu hình Wi-Fi & Nạp code ESP32-CAM

Firmware [esp32_cam_monitor.ino](../firmware/esp32_cam_monitor/esp32_cam_monitor.ino) **tự nhận diện** cả 2 bản Uno thông qua cờ cuối gói UART (`H` = Thủy canh / `S` = Bầu đất) để đổi nhãn & nút bấm tự động.

1. Trong thư mục `firmware/esp32_cam_monitor/`, sao chép `secrets.example.h` thành **`secrets.h`**.
   *(File `secrets.h` đã nằm trong `.gitignore` nên không bị lộ mật khẩu khi đẩy lên GitHub.)*
2. Mở `secrets.h` và điền thông tin Wi-Fi nhà bạn (bắt buộc **2.4 GHz** — ESP32 không hỗ trợ 5 GHz):
   ```cpp
   #define WIFI_SSID     "TEN_WIFI_NHA_BAN"
   #define WIFI_PASSWORD "MAT_KHAU_WIFI"
   #define MDNS_HOST     "uom-mam"
   ```
3. **Rút 2 dây UART (`U0T`/`U0R`) nối với Arduino Uno ra trước khi cắm đế nạp.**
4. Mở `esp32_cam_monitor.ino`, chọn Board `AI Thinker ESP32-CAM`, đúng cổng `COM`, bấm **Upload** *(nếu dùng FTDI rời thì nối `IO0` xuống `GND` khi nạp rồi rút ra sau khi nạp xong)*.
5. Cắm lại 2 dây UART đúng sơ đồ (qua cầu chia áp `1kΩ/2kΩ` vào `U0R`) và cấp nguồn `5.0V`.

---

## 4. Cách mở giao diện Web điều khiển

Khi ESP32-CAM kết nối Wi-Fi thành công, đèn Flash **nháy nhanh 2 lần** và gửi địa chỉ IP sang Arduino Uno:

1. **Cách 1 (dễ nhất):** Mở trình duyệt cùng mạng Wi-Fi và truy cập `http://uom-mam.local`.
2. **Cách 2 (đọc trên LCD):** Địa chỉ IP hiển thị **5 giây** trên LCD 1602 ngay khi ESP32-CAM vừa kết nối Wi-Fi.
3. **Cách 3 (dự phòng):** Kiểm tra danh sách thiết bị DHCP trên trang quản trị router Wi-Fi.

---

## 5. Hiệu chuẩn cảm biến & chỉnh lịch tưới

### A. Bản Ươm Thủy Canh (`arduino_uno_hydroponic.ino`)

1. **Hiệu chuẩn cảm biến TDS (`TDS_K_FACTOR`):**
   - Nhúng đầu dò cảm biến TDS Arduino và **bút đo TDS cầm tay** vào cùng một cốc nước dinh dưỡng đã khuấy đều (ví dụ `300 ppm`).
   - So sánh giá trị hiển thị trên LCD với bút đo TDS, rồi tính:
     `TDS_K_FACTOR_mới = TDS_K_FACTOR_cũ × (PPM_bút_đo / PPM_LCD)`
   - Cập nhật hằng số `const float TDS_K_FACTOR = 1.0;` và nạp lại Arduino Uno.
2. **Chỉnh lịch tưới ngấm đáy Ebb & Flow (Auto):**
   - `EBB_INTERVAL_MS`: mặc định `12UL * 3600UL * 1000UL` (**2 lần/ngày**). Đổi thành `24UL * 3600UL * 1000UL` nếu muốn tưới **1 lần/ngày**.
   - `EBB_DURATION_MS`: mặc định `90000UL` (**1.5 phút**; chỉnh trong khoảng `60000UL`–`120000UL` tùy tốc độ nước ngập 1/3–1/2 chiều cao giá thể).

### B. Bản Bầu Đất (`arduino_uno_soil.ino`)

1. **Giá trị khô (`SOIL_DRY_VAL`):** Để cảm biến khô hoàn toàn trong không khí/giá thể khô (mặc định `850`).
2. **Giá trị ướt (`SOIL_WET_VAL`):** Nhúng đầu đo (không ngập mạch trên) vào cốc nước/giá thể bão hòa (mặc định `380`).
3. Cập nhật 2 hằng số trong `arduino_uno_soil.ino` rồi nạp lại.

### C. Bảng ngưỡng nhiệt độ tham khảo

| Chế độ / Nhóm cây | G1 (Ủ hạt) | G2 (Cây con) | Đèn LED (G2) |
| --- | :---: | :---: | :---: |
| **Ươm Thủy Canh** *(G1: 1–4d, G2: 5–21d)* | Sưởi `24.0–26.0°C`, ẩm `80–90%` | **Tắt sưởi**, quạt/mái khi `>28°C` hoặc ẩm `>75%` | `14h/10h` *(12–16h/ngày)* |
| **Bầu Đất — Ưa ấm** *(cà chua, ớt, dưa leo, rau muống)* | `25.5–29.5°C` | `22.0–28.5°C` | `14h/10h` |
| **Bầu Đất — Ưa mát** *(xà lách, các loại cải)* | `18.0–22.0°C` | `16.0–22.0°C` | `14h/10h` |

---

## 6. Giao thức UART (`9600 bps`, kết thúc bằng `\n`)

| Chiều truyền | Định dạng gói tin | Ý nghĩa |
| --- | --- | --- |
| Uno → ESP32-CAM | `DATA,temp,hum,val,stage,auto,pump,heat,fan,led,mode` | Trạng thái mới nhất; `mode` = `H` (Thủy canh: `val` là TDS ppm) hoặc `S` (Bầu đất: `val` là % ẩm đất) |
| ESP32-CAM → Uno | `IP,192.168.1.xx` | Địa chỉ IP Wi-Fi để Uno hiển thị tạm 5s trên LCD 1602 |
| ESP32-CAM → Uno | `CMD:MODE` | Đổi chế độ Tự động ↔ Thủ công |
| ESP32-CAM → Uno | `CMD:STAGE` | Đổi giai đoạn G1 ↔ G2 |
| ESP32-CAM → Uno | `CMD:MIST` | Đảo Relay 1 — Bơm tưới ngấm đáy (Thủy canh) hoặc Bơm phun sương (Bầu đất) *(chỉ hiệu lực ở Thủ công)* |
| ESP32-CAM → Uno | `CMD:HEAT` | Đảo Relay 2 — Tấm sưởi *(chỉ hiệu lực ở Thủ công)* |
| ESP32-CAM → Uno | `CMD:FAN` | Đảo Relay 3 — Quạt & mái 0°/70° *(chỉ hiệu lực ở Thủ công)* |
| ESP32-CAM → Uno | `CMD:LED` | Đảo Relay 4 — Đèn LED *(chỉ hiệu lực ở Thủ công)* |
