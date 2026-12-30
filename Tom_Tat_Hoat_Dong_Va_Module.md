# Tóm Tắt Hoạt Động & Công Dụng Các Module — Bản v2.2 (Tưới Kép: Thủy Triều + Mưa)

Tài liệu ngắn gọn giúp bạn nắm nhanh **trạm ươm mầm 100% thủy canh (1 mạch `ESP32-S3-CAM`) vận hành ra sao** và **mỗi module làm nhiệm vụ gì**.

---

## 1. Tổng quan mục đích

**Trạm ươm mầm 100% thủy canh v2.2** trang bị **song song cả 2 chế độ tưới (Thủy triều Ebb & Flow + Tưới mưa nhẹ 4 béc)** có khóa chéo an toàn 2 bơm, cho phép bạn chọn kiểu tưới riêng cho từng giai đoạn `G1/G2` ngay trên **WebApp điện thoại (lưu NVS)** hoặc **Telegram Bot 4G/5G** (`/ebb`, `/rain`, `/mode_ebb`, `/mode_rain`, `/photo`).

Bố trí **3 khu vực tách biệt** đảm bảo an toàn điện – nước & chống rêu:
- **Bên trái:** Bảng mạch `ESP32-S3-CAM`, OLED, Relay, LM2596, Adapter `12V` (khô ráo).
- **Ở giữa:** Nhà kính mini mica chứa khay ươm 2 lớp tối màu + Rockwool (phủ Vermiculite) / mút xốp.
- **Bên phải:** Bình chứa dung dịch **tối màu / bọc đen** + ống nước đen + bơm chìm + TDS + DS18B20.

---

## 2. Sơ đồ nguyên lý hoạt động (1 mạch duy nhất)

```mermaid
flowchart LR
    S["Cảm biến (3.3V)\nDHT22 · TDS · DS18B20"] --> M["ESP32-S3-CAM (N16R8)\nWi-Fi · Camera · NTP · NVS"]
    B["Nút G1/G2\n(GPIO 47)"] --> M
    M --> O["OLED 0.96\" (3.3V)\nHiển thị tại chỗ"]
    M --> R["4 Relay (3.3V HIGH) + Servo\nBơm · Đối lưu · Hút · LED trắng"]
    M <--> P["Điện thoại\nhttp://uom-mam.local"]
```

Cứ mỗi **2 giây**, ESP32-S3-CAM đọc cả 3 cảm biến, cập nhật OLED, xử lý logic `G1/G2` và phục vụ giao diện Web trực tiếp (không còn độ trễ truyền UART qua Arduino Uno).

---

## 3. Hai giai đoạn tự động (tối ưu rau ăn lá khí hậu Việt Nam)

| Tiêu chí | **G1 — Ủ nảy mầm (Ngày 1–3)** | **G2 — Nuôi cây con (đến 2–3 lá thật)** |
| --- | --- | --- |
| **Tấm sưởi** | **ĐÃ BỎ** *(tránh nóng nước & ngủ nghỉ nhiệt ở xà lách)* | **ĐÃ BỎ** |
| **Đèn LED trắng `5000K–6500K`** | **TẮT** *(bật ngay khi ~50% hạt nhú mầm xanh)* | **BẬT đúng giờ NTP `06:00–20:00`** (`14h/ngày`) |
| **Quạt đối lưu nhẹ** | **TẮT** | **Chạy `15p bật / 15p nghỉ`** giờ sáng **+ `5p` sau tưới mưa** |
| **Quạt hút & Servo mở mái** | Giữ ẩm `80–90%`; xả khi `>26.5°C` hoặc `>90%` | Giữ thoáng; xả khi `>26.5°C`, ẩm `>72%` hoặc **nước `>26°C`** |
| **Tưới kép (chọn trên Web / TG)** | Mặc định: **Tưới mưa nhẹ** (`10s` / `12h`, nước sạch) | Mặc định: **Thủy triều** (`75s` / `12h`, `200–400 ppm`, hoặc đổi sang Mưa) |

---

## 4. Công dụng của từng module / linh kiện

| Module | Chân ESP32-S3 | Công dụng dễ hiểu |
| --- | :---: | --- |
| **ESP32-S3-WROOM-1 (N16R8) CAM** | Trung tâm | "Bộ não + Mắt camera + Wi-Fi": điều khiển toàn bộ trạm, xem ảnh trực tiếp, đồng bộ giờ NTP và nhớ G1/G2 bằng NVS. |
| **OLED 0.96" I2C (`SSD1306`)** | `GPIO 41 / 42` | Màn hình `3.3V` hiển thị G1/G2, giờ, nhiệt/ẩm KK, nhiệt nước, PPM, cảnh báo nóng & trạng thái 4 relay. |
| **Nút nhấn G1/G2** | `GPIO 47` | Chuyển nhanh giữa giai đoạn ủ hạt (`G1`) và cây con (`G2`). |
| **DHT22** | `GPIO 2` | Đo nhiệt độ & độ ẩm không khí trong buồng ươm. |
| **Module TDS analog** | `GPIO 1` *(ADC1)* | Đo nồng độ dinh dưỡng (**ppm**) trong bình chứa. |
| **DS18B20 chống nước** | `GPIO 14` | Đo nhiệt độ nước bình chứa để bù nhiệt TDS chuẩn và cảnh báo **`>26°C`** tránh thối rễ. |
| **Cụm Relay 4+1 kênh (jumper `HIGH`)** | `GPIO 38,39,40,48` + `3` | Đóng/cắt an toàn 5 thiết bị tải `12V` từ tín hiệu `3.3V` (khóa chéo 2 bơm). |
| **Bơm 1 (Thủy triều) + ống chống tràn** | `GPIO 38` *(R1)* | Bơm nước dâng đáy khay ngập 1/3 giá thể rồi xả cạn 100% về bình đen. |
| **Bơm 2 (Tưới mưa) + giàn 4 béc thấp** | `GPIO 3` *(R5)* | Phun mưa nhẹ từ trên xuống (dưới cam/LED), nước thừa tự thoát về bình. |
| **Quạt đối lưu nhẹ 12V** | `GPIO 39` *(R2)* | Thổi nhẹ tán lá ở G2 giúp thân cây mập, chống nấm cổ rễ & cháy chóp lá (*tipburn*). |
| **Quạt hút mini 12V** | `GPIO 40` *(R3)* | Xả nóng/ẩm ra ngoài khi mở mái. |
| **Đèn LED thanh trắng `5000K–6500K`** | `GPIO 48` *(R4)* | Ánh sáng quang hợp chuẩn cho rau ăn lá, mát & không ám tím ảnh camera. |
| **Servo SG90 / MG90S** | `GPIO 21` | Nâng cửa mái góc `70°` xả nhiệt/ẩm và đóng lại `0°`. |
| **Adapter 12V–3A + LM2596** | Nguồn tổng | Cấp `12V` cho tải và hạ xuống `5.0V` ổn định cho ESP32-S3, Relay, Servo. |
| **3× Diode `1N4007` + 2× Tụ `470µF`** | Bảo vệ | Dập xung điện cảm cho bơm/2 quạt và chống sụt áp reset ESP32-S3/Servo. |

---

## Liên kết nhanh

- **Excel BOM & Giá tiền (v2):** [BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx](BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx)
- **Sơ đồ đấu nối v2 (in A4):** [So_Do_Ket_Noi.html](So_Do_Ket_Noi.html)
- **Hướng dẫn nạp code & hiệu chuẩn:** [docs/03-firmware-and-calibration.md](docs/03-firmware-and-calibration.md)
- **Hướng dẫn thùng DWC Bước 0:** [docs/06-roadmap-stage2-hydroponics.md](docs/06-roadmap-stage2-hydroponics.md)
