# 02. Sơ đồ đấu nối chân & Cấp nguồn — Bản v2.2 (Tưới Kép · ESP32-S3-CAM)

Sơ đồ trực quan tương tác & in A4 ngang: [So_Do_Ket_Noi.html](../So_Do_Ket_Noi.html)

## Nguyên tắc nguồn 3 mức áp (`12V` · `5.0V` · `3.3V`)

- **Adapter `12V–3A`:** Cấp nhánh tải `12V DC` qua tiếp điểm `NO` của 5 Relay (2 bơm tưới khóa chéo, quạt đối lưu, quạt hút, đèn LED thanh trắng `5000K–6500K`) và cấp vào `IN+` của LM2596.
- **Mạch hạ áp LM2596:** Đo VOM chỉnh đúng **`5.0V`** trước khi nối vào: `5V` ESP32-S3-CAM (kèm tụ `470µF`), `VCC` cụm Relay 4+1 kênh, và `5V` Servo SG90 (kèm tụ `470µF`).
- **Nguồn `3.3V` (lấy từ chân `3.3V` ESP32-S3):** Cấp cho **OLED SSD1306**, **DHT22**, **module TDS analog**, và **DS18B20** (mọi chân GPIO ESP32-S3 chỉ chịu mức `3.3V`).
- **Nối chung toàn bộ `GND`.**

> [!WARNING]
> **Rút dây `5V` ngoài trước khi cắm cáp USB-C** nạp code để tránh xung đột nguồn.

## Bảng phân chân ESP32-S3-WROOM-1 (N16R8) CAM

*(Tránh hoàn toàn các chân Camera `GPIO 4–13, 15–18`, PSRAM `35–37`, USB `19–20`.)*

| Linh kiện | Nguồn | Chân ESP32-S3 | Ghi chú |
| --- | :---: | :---: | --- |
| Cảm biến TDS analog (`AOUT`) | `3.3V` | `GPIO 1` *(ADC1)* | Bắt buộc dùng ADC1 khi bật Wi-Fi |
| DHT22 (`DATA`) | `3.3V` | `GPIO 2` | Thêm trở `10kΩ` lên `3.3V` nếu loại rời 4 chân |
| DS18B20 chống nước (`DATA`) | `3.3V` | `GPIO 14` | Bắt buộc trở kéo lên **`4.7kΩ`** lên `3.3V` |
| Servo SG90 / MG90S (Tín hiệu) | `5.0V` | `GPIO 21` | PWM LEDC Timer 1 (không xung đột camera Timer 0) |
| OLED 0.96" I2C (`SDA / SCL`) | `3.3V` | `GPIO 41 / 42` | Địa chỉ `0x3C` |
| Nút nhấn chuyển G1/G2 | `GND` | `GPIO 47` | `INPUT_PULLUP` nội |
| Relay 1 — Bơm 1 Thủy triều (Ebb & Flow) 12V | `5V / 12V` | `GPIO 38` | Jumper **`HIGH`** (`3.3V`) + diode `1N4007` + ống xả tràn |
| Relay 2 — Quạt đối lưu nhẹ 12V | `5V / 12V` | `GPIO 39` | Ráo lá `5p` sau tưới mưa G2 + diode `1N4007` |
| Relay 3 — Quạt hút 12V (5×5 cm) | `5V / 12V` | `GPIO 40` | Diode `1N4007` |
| Relay 4 — LED thanh trắng 12V | `5V / 12V` | `GPIO 48` | `5000K–6500K` |
| Relay 5 — Bơm 2 Tưới mưa nhẹ 12V (module 1 kênh) | `5V / 12V` | `GPIO 3` | Jumper **`HIGH`** (`3.3V`) + diode `1N4007` · Khóa chéo R1 |

## Chống nhiễu & an toàn thủy canh

- **4 diode `1N4007` (+1 dự phòng):** Mắc song song ngược cực sát 2 cực của **2 bơm** và **2 quạt 12V** (vạch bạc hướng về `+12V` / tiếp điểm `NO`).
- **2 tụ `470µF–1000µF (16V)`:** 1 tụ sát `5V/GND` ESP32-S3-CAM, 1 tụ sát `5V/GND` Servo.
- **Cách ly điện–nước & chống rêu:** Đặt bình chứa dung dịch tối màu (hoặc bọc băng dính đen) + ống dẫn **màu đen** ở **bên phải**, tách xa hoàn toàn bo mạch bên trái.
