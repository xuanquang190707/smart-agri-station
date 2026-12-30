# 01. Danh sách linh kiện (BOM) & Dự toán chi phí

Tổng chi phí ước tính cho **Giai đoạn 1 — Trạm ươm mầm tự động**: **~850.000 – 1.550.000₫** (chưa tính linh kiện chống nhiễu nhỏ và vật tư thủy canh DWC khởi đầu).

## 1. Bảng linh kiện chính (Trạm ươm mầm nền tảng)

| Nhóm linh kiện | Tên linh kiện | SL | Giá tham khảo |
| --- | --- | :---: | --- |
| Điều khiển & Hiển thị | Kit Arduino Uno R3 (kèm cáp nạp) | 1 | 89.000 – 185.000₫ |
| Điều khiển & Hiển thị | Module ESP32-CAM (AI-Thinker) + đế nạp Micro USB | 1 | 150.000 – 220.000₫ |
| Điều khiển & Hiển thị | Màn hình LCD 1602 kèm module I2C | 1 | 40.000 – 60.000₫ |
| Điều khiển & Hiển thị | Breadboard 400 lỗ + Dây cắm đực/cái + Trở 1kΩ, 2kΩ | 1 bộ | 35.000 – 50.000₫ |
| Cảm biến | Cảm biến nhiệt độ & độ ẩm không khí DHT22 | 1 | 32.000 – 60.000₫ |
| Cảm biến | Cảm biến độ ẩm đất điện dung *(dùng cho bản Bầu Đất; bản Thủy Canh đổi sang TDS — xem mục 2)* | 1 | 25.000 – 45.000₫ |
| Cơ cấu chấp hành | Module Relay 4 kênh 5V (kích mức LOW) | 1 | 35.000 – 55.000₫ |
| Cơ cấu chấp hành | Tấm sưởi ấm ươm mầm (Seedling Heat Mat cỡ nhỏ) | 1 | 80.000 – 150.000₫ |
| Cơ cấu chấp hành | Đèn LED tuýp quang hợp mini (20–30 cm) | 1 | 50.000 – 120.000₫ |
| Cơ cấu chấp hành | Bộ bơm mini 12V + ống dây *(bản Bầu Đất kèm béc phun sương; bản Thủy Canh dùng ống tưới ngấm đáy)* | 1 bộ | 85.000 – 170.000₫ |
| Cơ cấu chấp hành | Động cơ Servo SG90/MG90S | 1 | 25.000 – 55.000₫ |
| Cơ cấu chấp hành | Quạt hút mini 12V (4x4 hoặc 5x5 cm) | 1 | 15.000 – 30.000₫ |
| Nguồn & Cơ khí | Adapter 12V – 3A + Mạch hạ áp LM2596 (chỉnh ra 5.0V) | 1 bộ | 70.000 – 100.000₫ |
| Nguồn & Cơ khí | Vỏ nhà kính mica trong + Giá gỗ + 2 khay ươm 12 ô | 1 bộ | 200.000 – 350.000₫ |

## 2. Linh kiện chuyển đổi Trạm ươm mầm sang Ươm Thủy Canh *(Khuyên dùng)*

Nếu triển khai chế độ **Ươm Thủy Canh (Ebb & Flow + TDS)** theo [06-roadmap-stage2-hydroponics.md](06-roadmap-stage2-hydroponics.md), thay thế/bổ sung các mục sau:

| Hạng mục | Thay thế cho | Ghi chú |
| --- | --- | --- |
| **Khay ươm thủy canh 2 lớp phẳng** (khay có rãnh thoát + khay hứng dưới) | Khay bầu đất 12 ô | Cho phép nước ngấm đáy rồi rút ngược về bình chứa |
| **Bông khoáng Rockwool** (đục sẵn lỗ) + **đá Vermiculite** *(hoặc mút xốp ươm hạt pH=7)* | Giá thể đất | Rockwool cần ngâm nước `pH 5.5–6.0` trước khi gieo |
| **Module cảm biến TDS analog** *(chân tín hiệu → `A0`)* | Cảm biến độ ẩm đất | Thả đầu dò vào bình chứa dinh dưỡng để đọc nồng độ PPM |
| **Bình chứa dung dịch nhỏ + ống dẫn nước tưới ngấm đáy** | Béc phun sương trên cao | Đặt ở **bên phải**, tách xa hoàn toàn bảng mạch Arduino bên trái |

## 3. Bảng vật tư Hệ thống Thủy canh DWC khởi đầu (Giai đoạn 2A)

*(Dùng để nuôi tiếp 6–12 cây xà lách / cải sau khi cây con đạt 2–3 lá thật trong trạm ươm.)*

| Nhóm vật tư | Tên vật tư | Ghi chú |
| --- | --- | --- |
| Thùng chứa & cấp oxy | Thùng xốp / nhựa tối màu có nắp (20–30L, sâu 20–30 cm) | Nếu sáng màu cần bọc giấy bạc hoặc dán băng dính đen chặn nắng |
| Thùng chứa & cấp oxy | Rọ nhựa thủy canh cỡ `65×65 mm` | Số lượng 6–12 rọ tùy kích thước nắp thùng |
| Thùng chứa & cấp oxy | Máy sủi oxy bể cá + dây hơi + đá sủi | Chạy liên tục 24/7 *(nếu làm giàn hồi lưu thì đổi sang bơm chìm + Timer)* |
| Ươm hạt giống | Hạt giống dễ trồng (xà lách, cải xanh, cải ngọt, rau muống) | |
| Ươm hạt giống | Mút xốp ươm hạt (`pH = 7`) hoặc bông khoáng Rockwool + đá Vermiculite | Mút xốp dùng ngay; Rockwool cần ngâm `pH ≈ 5.5–6.0` |
| Dinh dưỡng & đo kiểm | Cặp dinh dưỡng thủy canh pha sẵn **Part A + Part B** (rau ăn lá) | **Không đổ trực tiếp A và B đậm đặc vào nhau** |
| Dinh dưỡng & đo kiểm | Bút đo TDS *(hoặc bút gộp pH/EC/TDS)* | Kiểm tra PPM dung dịch & hiệu chuẩn module TDS Arduino |
| Dinh dưỡng & đo kiểm | Giấy quỳ / dung dịch test pH *(hoặc bút pH)* | Giữ chuẩn `pH 5.5–6.5` cho rau ăn lá |
| Dinh dưỡng & đo kiểm | Chai **`pH Down`** | Hạ pH khi nước quá kiềm |

## 4. Linh kiện bổ sung khuyến nghị (chống nhiễu & an toàn)

Chi phí chỉ khoảng ~20.000 – 50.000₫ nhưng giúp hệ thống chạy ổn định, tránh treo Arduino hoặc reset ESP32-CAM:

| Linh kiện | SL | Mục đích | Vị trí lắp |
| --- | :---: | --- | --- |
| Diode `1N4007` (chống dòng ngược / flyback) | 2 | Dập xung điện cảm khi ngắt bơm và quạt, tránh treo Arduino / cháy tiếp điểm relay | Mắc song song **ngược cực** sát 2 cực của bơm 12V và quạt hút 12V (vạch trắng hướng về `+12V`) |
| Tụ hóa lọc nguồn `470µF–1000µF` (10V hoặc 16V) | 2 | Chống sụt áp đột ngột (brownout) khi ESP32-CAM phát Wi-Fi / bật Flash hoặc khi Servo quay | 1 tụ sát chân `5V`/`GND` của ESP32-CAM, 1 tụ sát chân `5V`/`GND` của Servo |
| Điện trở `10kΩ` | 1 | Kéo lên (pull-up) đường dữ liệu DHT22 | Nối giữa `DATA` và `VCC` của DHT22 *(chỉ cần nếu mua cảm biến rời 4 chân không kèm mạch)* |
| Đầu dò nhiệt độ chống nước `DS18B20` *(tùy chọn nâng cấp)* | 1 | Đo trực tiếp nhiệt độ giá thể hoặc nhiệt độ nước bình chứa | Cắm vào bầu giá thể / bình chứa dinh dưỡng |

> [!CAUTION]
> **Cảnh báo mua hàng rất quan trọng — Kiểm tra điện áp Tấm sưởi & Đèn LED:**
> Rất nhiều **tấm sưởi ươm mầm (Seedling Heat Mat)** và **đèn LED quang hợp** bán tại Việt Nam dùng điện **220V AC** hoặc **5V USB**, **không phải 12V DC**.
> - Trước khi đặt mua, hãy hỏi rõ shop điện áp hoạt động.
> - **Khuyên dùng:** Chọn toàn bộ tải **12V DC** (bơm, quạt, tấm sưởi, đèn LED) để đi chung adapter 12V–3A an toàn và gọn dây.
> - Nếu bắt buộc dùng thiết bị **220V AC**, phải tách riêng module relay cách ly quang, bọc kín hộp nhựa chống ẩm, dùng dây điện đạt chuẩn và **tuyệt đối không để chung bo mạch 5V/12V gần khu vực nước/sương**.
> - Đồng thời kiểm tra **tổng dòng tiêu thụ**: nếu tất cả tải 12V + mạch hạ áp 5V hoạt động cùng lúc vượt quá 2.5A, hãy nâng adapter lên **12V – 5A**.
