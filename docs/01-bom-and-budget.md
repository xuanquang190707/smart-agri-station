# 01. Danh sách linh kiện (BOM) & Dự toán chi phí — Bản v2.2 (Tưới Kép: Thủy Triều + Tưới Mưa)

Phiên bản **v2.2** trang bị **song song cả 2 bơm (Thủy triều Ebb & Flow + Tưới mưa nhẹ 4 béc)** dùng **Relay 4 kênh + 1 kênh rời (tổng 5 kênh)** để bạn chọn 1 trong 2 ngay trên Web điện thoại hoặc Telegram Bot 4G.

> File Excel chuẩn kèm công thức tự tính: [BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx](../BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx) · [bản CSV xem nhanh](../BOM_Linh_Kien_Va_Gia_Tien.csv)

## 1. Giai đoạn 1 — Trạm ươm mầm 100% Thủy Canh (Mục 1–20)

| Nhóm | STT | Tên linh kiện | SL | Giá tham khảo (VNĐ) | Ghi chú |
| --- | :-: | --- | :-: | --- | --- |
| Điều khiển | 1 | **ESP32-S3-WROOM-1 (N16R8) CAM** (OV2640 + USB-C) | 1 | 180.000 – 260.000₫ | Tránh mua bản mini XIAO (ít chân GPIO) |
| Hiển thị | 2 | **Màn hình OLED 0.96" I2C (SSD1306, 3.3V)** | 1 | 45.000 – 65.000₫ | `GPIO 41/42`, địa chỉ `0x3C` |
| Phụ kiện | 3 | Breadboard 400 lỗ + Dây cắm + Nút nhấn G1/G2 | 1 | 30.000 – 45.000₫ | Không còn cần trở cầu chia áp UART |
| Cảm biến | 4 | **DHT22** (nhiệt & ẩm không khí) | 1 | 32.000 – 60.000₫ | `GPIO 2`, cấp `3.3V` |
| Cảm biến | 5 | **Module cảm biến TDS analog** (`3.3–5.5V`) | 1 | 90.000 – 180.000₫ | `GPIO 1` (ADC1), cấp `3.3V` |
| Cảm biến | 6 | **Đầu dò nhiệt độ nước chống nước `DS18B20`** | 1 | 25.000 – 45.000₫ | `GPIO 14` + trở `4.7kΩ`; bù nhiệt TDS & cảnh báo `>26°C` |
| Chấp hành | 7 | **Relay 4 kênh + 1 Relay 1 kênh 5V (kích `3.3V`, jumper `HIGH`)** | 1 bộ | 55.000 – 80.000₫ | `GPIO 38, 39, 40, 48` + `GPIO 3` (Bơm mưa) |
| Chấp hành | 8 | **Đèn LED thanh 12V DC trắng `5000K–6500K`** (20–30 cm) | 1 | 50.000 – 120.000₫ | Rõ màu cây trên camera, mát hơn LED tím |
| Chấp hành | 9 | **2 Bơm chìm mini 12V (Thủy triều + Tưới mưa) + ống đen & 4 béc mưa** | 1 bộ | 130.000 – 230.000₫ | Bơm 1 không van 1 chiều; Bơm 2 đẩy giàn mưa thấp dưới cam |
| Chấp hành | 10 | **Động cơ Servo SG90 / MG90S** | 1 | 25.000 – 55.000₫ | `GPIO 21`, nguồn `5V` từ LM2596 |
| Chấp hành | 11 | **Quạt hút xả nhiệt/ẩm mini 12V** (5×5 cm) | 1 | 15.000 – 30.000₫ | Relay 3 (`GPIO 40`) |
| Chấp hành | 12 | **Quạt đối lưu nhẹ mini 12V** (4×4 hoặc 5×5 cm) | 1 | 15.000 – 30.000₫ | Relay 2 (`GPIO 39`) — thay tấm sưởi |
| Nguồn | 13 | **Adapter 12V–3A + Mạch hạ áp LM2596** | 1 | 70.000 – 100.000₫ | Chỉnh VOM đúng `5.0V` trước khi nối mạch |
| Cơ khí | 14 | Vỏ nhà kính mica trong + Khung/giá gỗ | 1 | 200.000 – 350.000₫ | ~300×240×245 mm, cửa mái bản lề |
| Thủy canh | 15 | Khay ươm 2 lớp tối màu (có ống chống tràn & xả đáy) | 1 | 35.000 – 70.000₫ | Dùng chung cho cả Thủy triều & Tưới mưa ráo nước |
| Thủy canh | 16 | Bình chứa dung dịch tối màu / bọc đen (1–2L) | 1 | 25.000 – 50.000₫ | Đặt bên phải, cách xa mạch điện |
| Thủy canh | 17 | Rockwool + Đá Vermiculite *(hoặc mút xốp pH=7)* | 1 | 40.000 – 85.000₫ | Phủ Vermiculite chắn sáng mặt giá thể |
| Bảo vệ | 18 | Diode chống dòng ngược **`1N4007`** | 5 | 5.000 – 10.000₫ | Song song ngược cực sát 2 bơm & 2 quạt 12V (dư 1 dự phòng) |
| Bảo vệ | 19 | Tụ hóa lọc nguồn **`470µF–1000µF` (16V)** | 2 | 6.000 – 12.000₫ | Sát chân `5V/GND` ESP32-S3 & Servo |
| Bảo vệ | 20 | Trở kéo lên `4.7kΩ` (`DS18B20`) + `10kΩ` (`DHT22` rời) | 4 | 4.000 – 8.000₫ | Kéo lên nguồn `3.3V` |

**Tổng Giai đoạn 1 (v2.2):** **~1.077.000 – 1.885.000₫**

## 2. Giai đoạn 2A — Thùng Thủy canh DWC khởi đầu (Mục 21–27)

| STT | Tên vật tư | SL | Giá tham khảo (VNĐ) | Ghi chú |
| :-: | --- | :-: | --- | --- |
| 21 | Thùng xốp / nhựa tối màu có nắp (20–30L, sâu 20–30 cm) | 1 | 50.000 – 120.000₫ | Bọc đen/giấy bạc nếu thùng sáng màu |
| 22 | Rọ nhựa thủy canh `65×65 mm` | 12 | 18.000 – 36.000₫ | Tâm lỗ cách nhau 15–20 cm |
| 23 | Máy sủi oxy bể cá + dây hơi + đá sủi | 1 | 55.000 – 110.000₫ | Chạy liên tục 24/7 trong thùng DWC |
| 24 | Dinh dưỡng **Part A + Part B** (rau ăn lá) | 1 cặp | 70.000 – 140.000₫ | **Không trộn trực tiếp đậm đặc** |
| 25 | Bút đo TDS cầm tay | 1 | 60.000 – 150.000₫ | Đo nước thùng & hiệu chuẩn TDS ESP32-S3 |
| 26 | Giấy quỳ / test pH + chai `pH Down` | 1 | 45.000 – 110.000₫ | Giữ chuẩn `pH 5.5–6.5` |
| 27 | Hạt giống rau ăn lá | 3 gói | 30.000 – 60.000₫ | Xà lách, cải xanh, cải ngọt, rau muống |

**Tổng Giai đoạn 2A:** **~328.000 – 726.000₫**  
**Tổng cộng trọn bộ (v2.2):** **~1.405.000 – 2.611.000₫**
