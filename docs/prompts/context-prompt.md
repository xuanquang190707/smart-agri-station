# Prompt tóm tắt (dùng để tiếp tục phát triển với AI sau này)

## Phiên bản v2 mới nhất (100% Thủy Canh — 1 mạch ESP32-S3-CAM)

```text
Tôi đang phát triển hệ thống nông nghiệp thông minh 100% THỦY CANH từ gieo hạt đến thu hoạch:
1. Giai đoạn 1 — Trạm ươm mầm 100% thủy canh tự động (v2):
   - Dùng DUY NHẤT 1 mạch ESP32-S3-WROOM-1 (N16R8) CAM (OV2640 + USB-C), bỏ hoàn toàn Arduino Uno, cầu chia áp UART, tấm sưởi đáy và chế độ bầu đất.
   - Màn hình OLED 0.96" I2C SSD1306 (3.3V, GPIO 41/42), nút nhấn G1/G2 (GPIO 47, lưu NVS Preferences), cảm biến TDS analog 3.3V (GPIO 1 ADC1), DHT22 (GPIO 2), đầu dò nhiệt độ nước DS18B20 + trở 4.7kΩ (GPIO 14, bù nhiệt TDS & cảnh báo >26°C), Servo SG90 mở mái (GPIO 21, LEDC Timer 1).
   - Module Relay 4 kênh 5V hỗ trợ kích 3.3V (jumper HIGH): GPIO 38 (Bơm Ebb & Flow 12V + ống đen), GPIO 39 (Quạt đối lưu nhẹ tán lá 12V, G2 chạy 15p/15p), GPIO 40 (Quạt hút xả nhiệt/ẩm 12V), GPIO 48 (Đèn LED thanh trắng 5000K-6500K 12V bật theo giờ NTP 06:00-20:00).
   - Khay 2 lớp tối màu + bình chứa bọc đen chống rêu tảo; G1 (nước sạch, 90s/24h, không cần sủi); G2 (200-400 ppm, 90s/12h, xả nhiệt/ẩm >26.5°C hoặc >70% hoặc nước >26°C).
   - WebServer nội bộ http://uom-mam.local xem ảnh camera, thông số JSON tức thì và điều khiển Tự động / Thủ công (bơm tự ngắt an toàn sau 3 phút).
2. Giai đoạn 2A: Chuyển cây con đủ 2–3 lá thật sang thùng Thủy canh tĩnh có sục khí DWC (20–30L, 6–12 cây xà lách/cải, pH 5.5–6.5, Part A+B không trộn đậm đặc).
3. Giai đoạn 2B/2C (Mở rộng sau): Thủy canh hồi lưu tự cân bằng pH/EC và Giàn Robot Khí canh Gantry Aeroponics (camera đo diện tích lá + ExG).

Hãy hỗ trợ tôi tối ưu/mở rộng hệ thống trên (ưu tiên giải pháp thực tế, chống rêu tảo, chống nhiễu phần cứng, chi phí hợp lý tại Việt Nam).
```
