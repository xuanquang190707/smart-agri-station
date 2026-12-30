# Prompt tóm tắt (dùng để tiếp tục phát triển với AI sau này)

## Phiên bản tổng hợp mới nhất (Ươm mầm Thủy canh Ebb & Flow + DWC Bước 0)

Copy đoạn dưới đây vào phiên làm việc AI mới khi muốn phát triển tiếp toàn bộ hệ thống hiện tại:

```text
Tôi đang phát triển hệ thống nông nghiệp thông minh khép kín từ gieo hạt đến thu hoạch:
1. Giai đoạn 1 (Trạm ươm mầm thủy canh tự động — Nhà kính mini mica + Arduino Uno R3 + ESP32-CAM):
   - Khay ươm 2 lớp phẳng đặt bông khoáng Rockwool (ngâm pH ~5.5) rắc đá Vermiculite hoặc mút xốp (pH = 7).
   - Thay phun sương bằng tưới ngấm đáy Ebb & Flow mini (bơm Relay D4 chạy 1–2 lần/ngày, ngập 1/3–1/2 giá thể trong 1–2 phút rồi xả rút về bình chứa bên phải, tách xa bảng mạch bên trái).
   - Thay cảm biến độ ẩm đất điện trở bằng cảm biến TDS analog (A0) thả trong bình chứa dinh dưỡng.
   - Đọc DHT22 (D2), nút chuyển G1/G2 (D8), LCD 1602 I2C (A4/A5), Servo mở mái (D9), 4 Relay (D4: Bơm Ebb & Flow, D5: Tấm sưởi, D6: Quạt hút, D7: Đèn LED).
   - 2 chế độ: G1 (Ủ hạt ngày 1–4: tắt LED, sưởi 24–26°C, giữ ẩm 80–90%, nước sạch pH ~5.5) và G2 (Cây non ngày 5–21: LED 14h/ngày cách ngọn 10–15 cm, TẮT SƯỞI tránh thối rễ, mở mái/bật quạt khi >28°C hoặc >75%, dinh dưỡng loãng 200–400 ppm).
   - ESP32-CAM giao tiếp UART (D10/D11 qua cầu chia áp 1k/2k sang U0R/U0T) hiển thị WebServer nội bộ tự nhận diện chế độ H/S (TDS ppm vs ẩm đất %, Tưới ngấm đáy vs Phun sương).
2. Giai đoạn 2A (Đang chuẩn bị): Chuyển cây con đủ 2–3 lá thật sang thùng Thủy canh tĩnh có sục khí DWC (20–30L, 6–12 cây xà lách/cải, pH 5.5–6.5, Part A+B không trộn đậm đặc).
3. Giai đoạn 2B/2C (Mở rộng sau): Thủy canh hồi lưu tự cân bằng pH/EC (bơm định lượng vòng kín) và Giàn Robot Khí canh Gantry Aeroponics (camera đo diện tích lá + chỉ số ExG = 2G - R - B).

Hãy hỗ trợ tôi tối ưu/mở rộng hệ thống trên (ưu tiên giải pháp thực tế, chống nhiễu phần cứng, chi phí hợp lý tại Việt Nam).
```

---

## Bản prompt gốc (Phiên bản bầu đất + phun sương)

```text
Tôi đang phát triển một hệ thống nông nghiệp thông minh theo lộ trình từ khâu gieo hạt đến khi cây trưởng thành:
1. Giai đoạn 1 (Đang làm): Trạm ươm mầm & gieo hạt tự động (Nhà kính mini mica) kết hợp Arduino Uno R3 và ESP32-CAM (AI-Thinker).
   - Arduino Uno đọc cảm biến DHT22, độ ẩm đất (A0), nút nhấn chuyển giai đoạn (D8), hiển thị LCD 1602 I2C (A4/A5), điều khiển Servo mở mái (D9) và 4 Relay (D4: Bơm phun sương, D5: Tấm sưởi đáy, D6: Quạt hút, D7: Đèn LED quang hợp).
   - Chạy 2 chế độ: G1 (Ủ hạt: ấm, ẩm cao, tắt đèn) và G2 (Cây non: thoáng hơn tránh nấm, bật đèn LED 14h/ngày). Có chống dội, dải trễ Hysteresis, phun sương 4s nghỉ 3 phút.
   - ESP32-CAM kết nối với Arduino qua UART (SoftwareSerial D10/D11 trên Uno qua cầu chia áp 1k/2k sang U0R/U0T của ESP32-CAM), tạo WebServer nội bộ để xem ảnh hạt nảy mầm (làm mới mỗi 1.5s), xem thông số, bật Flash và chuyển chế độ Tự động / Thủ công.
2. Giai đoạn 2 (Mở rộng sau khi cây ra 2-3 lá thật): Chuyển cây sang Giàn Robot Khí canh chính xác (Gantry Aeroponics) dùng ray trượt camera đo diện tích lá + chỉ số ExG, kết hợp bồn hồi lưu tự cân bằng pH/EC.

Hãy hỗ trợ tôi tối ưu/mở rộng hệ thống trên (ưu tiên giải pháp thực tế, chống nhiễu phần cứng, chi phí hợp lý tại Việt Nam).
```
