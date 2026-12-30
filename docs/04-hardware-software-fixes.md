# 04. Tổng hợp các cải tiến kỹ thuật (v1 → v2 → v2.1: 100% Thủy Canh)

| # | Vấn đề trước đây | Cách khắc phục ở bản v2 / v2.1 (1 mạch ESP32-S3-CAM) |
| :-: | --- | --- |
| 1 | **Tấm sưởi gây hại trong 100% thủy canh:** Xà lách bị ngủ nghỉ nhiệt (`>24°C`), nước nóng tụt oxy gây thối rễ *Pythium*, bay hơi tích muối. | **Bỏ hẳn tấm sưởi**; dùng `Relay 2 (GPIO 39)` cho **Quạt đối lưu nhẹ** chạy xen kẽ `15p/15p` giúp thân mập, chống nấm & cháy chóp lá (*tipburn*). |
| 2 | **2 bo mạch + cầu chia áp UART dễ nhiễu & xung đột `Servo`/`SoftwareSerial`.** | Gộp thành **1 mạch `ESP32-S3-WROOM-1 (N16R8) CAM`**; bỏ cầu chia áp UART; dùng PWM phần cứng **`driver/ledc.h` Timer 1** riêng biệt với camera Timer 0. |
| 3 | **Bù nhiệt TDS bằng nhiệt không khí (DHT22) sai ~10% khi đèn bật** và không biết nước bị nóng. | Bổ sung đầu dò **`DS18B20` chống nước (`GPIO 14`)** thả bình chứa để bù nhiệt TDS chuẩn + cảnh báo **`!NONG!`** & tự xả nhiệt khi nước **`> 26°C`**. |
| 4 | **Mất giờ chiếu sáng khi mất điện** (chỉ đếm `millis()`). | Đồng bộ **giờ thật NTP (UTC+7)** bật đèn đúng **`06:00–20:00`** (có `millis()` dự phòng nếu rớt mạng) + lưu giai đoạn `G1/G2` vào **NVS `Preferences`**. |
| 5 | **Bùng phát rêu tảo & sọc tím trên camera.** | Đổi sang **bình chứa tối màu / bọc đen + ống nước màu đen** + **đèn LED thanh trắng `5000K–6500K`** (ảnh camera trung thực, mát hơn LED tím). |
| 6 | **Không tương thích điện áp `3.3V` khi lên ESP32-S3.** | Chuyển màn hình sang **OLED 0.96" `SSD1306` (`3.3V`)**, cấp `3.3V` cho TDS/DHT22/DS18B20, đọc TDS qua `analogReadMilliVolts(1)` (`ADC1`), chọn **Relay jumper `HIGH`**. |
| 7 | **Bảo vệ phần cứng & Web UI.** | Ghi `RELAY_OFF` trước `pinMode(OUTPUT)`; 3 diode `1N4007`; 2 tụ `470µF`; bơm thủ công tự ngắt cứng sau `60s`; API `/status`, `/cmd`, `/config`. |
| 8 | **Nhúng đáy liên tục + phun sương bề mặt dễ úng/thối mầm (v2.1).** | Chuyển sang **giàn tưới mưa nhẹ từ trên** (béc thấp dưới camera/LED) + **khay thoát ráo 100%** không đọng vũng; tự bật **quạt đối lưu `5p`** sau nhịp tưới G2 làm ráo lá; ươm `10–14 ngày` rồi chuyển lên **Tháp thủy canh / DWC**. |
| 9 | **Phải cắm cáp nạp lại code khi chỉnh ngưỡng & không xem được qua 4G (v2.1).** | Thêm bảng **`⚙ Cài đặt tham số`** ngay trên Web điện thoại (lưu bền NVS, chỉnh cả `tdsK` trực tiếp) + **Telegram Bot tích hợp sẵn** (`WiFiClientSecure`) gửi ảnh `/photo`, điều khiển & cảnh báo chủ động qua 4G/5G. |
| 10 | **Muốn có cả Thủy triều lẫn Tưới mưa để linh hoạt đổi theo từng lô cây (v2.2).** | Bổ sung **Relay 5 (`GPIO 3`, module 1 kênh)** + **Bơm 2** + **ống chống tràn** trong khay hứng; khóa chéo phần mềm 2 bơm giữ an toàn nguồn `12V–3A`; chọn `Tắt / Mưa / Triều` riêng cho G1/G2 trên Web & Telegram (`/ebb`, `/rain`, `/mode_ebb`, `/mode_rain`). |
