# Tóm Tắt Hoạt Động & Công Dụng Các Module — Trạm Ươm Mầm Tự Động

Tài liệu ngắn gọn, dễ hiểu giúp bạn nắm nhanh **trạm ươm mầm thủy canh vận hành ra sao** và **mỗi module làm nhiệm vụ gì** trước khi bắt đầu lắp mạch hoặc thuyết trình dự án.

---

## 1. Tổng quan mục đích

**Trạm ươm mầm thủy canh tự động** là một nhà kính mini có kiểm soát môi trường (**nhiệt độ, độ ẩm, ánh sáng, thông gió và tưới ngấm đáy**), giúp hạt giống nảy mầm đều và phát triển khỏe mạnh cho đến khi đạt **2–3 cặp lá thật** — sẵn sàng chuyển sang **thùng thủy canh DWC (20–30L)**.

Toàn bộ trạm chia làm **3 khu vực vật lý tách biệt** để đảm bảo an toàn điện – nước:
- **Bên trái:** Bảng mạch điều khiển & nguồn (giữ khô ráo).
- **Ở giữa:** Nhà kính mini mica chứa khay ươm 2 lớp và giá thể (Rockwool / mút xốp).
- **Bên phải:** Bình chứa dung dịch dinh dưỡng & bơm chìm (đặt xa mạch điện).

---

## 2. Sơ đồ nguyên lý hoạt động

```mermaid
flowchart LR
    S["Cảm biến\nDHT22 (nhiệt/ẩm KK)\nTDS (nồng độ PPM)"] --> U["Arduino Uno R3\n(Bộ não xử lý\nlogic G1 / G2)"]
    B["Nút nhấn D8\n(Chuyển G1 ↔ G2)"] --> U
    U --> L["LCD 1602 I2C\n(Hiển thị tại chỗ)"]
    U --> R["4 Relay + Servo\n(Bơm, Sưởi, Quạt,\nĐèn LED, Mở mái)"]
    U <-->|"UART 9600 bps"| E["ESP32-CAM\n(Wi-Fi WebServer\n+ Camera + Flash)"]
    E <--> P["Điện thoại\nhttp://uom-mam.local"]
```

Cứ mỗi **2 giây**, Arduino Uno đọc cảm biến, so sánh với ngưỡng cài sẵn của giai đoạn hiện tại (`G1` hoặc `G2`), tự bật/tắt các thiết bị phù hợp, cập nhật màn hình LCD và gửi dữ liệu sang ESP32-CAM để bạn theo dõi từ điện thoại.

---

## 3. Cách trạm hoạt động theo 2 giai đoạn tự động

| Tiêu chí | **G1 — Ủ nảy mầm (Ngày 1–4)** | **G2 — Nuôi cây con (Ngày 5–21)** |
| --- | --- | --- |
| **Mục tiêu** | Hạt hút nước, giữ ấm & ẩm để nứt mầm đồng đều | Cây ra lá mầm & 2–3 lá thật, thân mập, không bị nấm/vống |
| **Đèn LED quang hợp** | **TẮT** (giai đoạn ủ chưa cần sáng mạnh) | **BẬT 14 giờ sáng / 10 giờ tối** (treo cách ngọn `10–15 cm`) |
| **Tấm sưởi đáy** | Bật khi `< 24.0°C`, tắt khi `≥ 26.0°C` | **TẮT HẲN** *(tránh nóng nước gây thối rễ)* |
| **Quạt hút & Servo mở mái** | Đóng giữ ẩm `80–90%`; chỉ mở khi `> 28.5°C` hoặc ẩm `> 92%` | Mở mái `70°` + bật quạt khi `> 28.0°C` hoặc ẩm `> 75%` |
| **Bơm tưới ngấm đáy (Ebb & Flow)** | Dùng **nước sạch** (`pH ≈ 5.5` nếu dùng Rockwool) | **Dinh dưỡng loãng 200–400 ppm**; tự bơm `90 giây` mỗi `12 giờ` (ngập `1/3–1/2` giá thể rồi xả rút ngược về bình) |

### Tính năng hỗ trợ thêm
- **Tự động (`AUTO`) vs Thủ công (`MANUAL`):** Mặc định chạy `AUTO`. Trên giao diện Web điện thoại bạn có thể chuyển sang `MANUAL` để bật/tắt thử từng thiết bị (bơm vẫn tự ngắt an toàn sau `3 phút` tránh tràn khay).
- **Nhớ giai đoạn khi mất điện:** Giai đoạn `G1/G2` được lưu trong bộ nhớ `EEPROM` của Arduino, có điện lại vẫn chạy đúng chế độ cũ.
- **Tự tắt đèn Flash:** Đèn Flash soi hạt trên ESP32-CAM tự tắt sau `2 phút` để tránh quá nhiệt.
- **Ghi chú bản Bầu Đất (`arduino_uno_soil.ino`):** Nếu thay khay thủy canh bằng khay bầu đất, trạm sẽ đọc cảm biến độ ẩm đất điện dung (`A0`) và phun sương nhịp ngắn `4 giây`, nghỉ `3 phút`.

---

## 4. Công dụng của từng module / linh kiện

### A. Nhóm điều khiển & hiển thị

| Module | Chân Uno | Công dụng dễ hiểu |
| --- | :---: | --- |
| **Arduino Uno R3** | Trung tâm | "Bộ não" của trạm: đọc cảm biến, ra quyết định bật/tắt relay & servo theo G1/G2, hiển thị LCD và nhận lệnh từ ESP32-CAM. |
| **ESP32-CAM (AI-Thinker)** | `D10 / D11` *(UART)* | Phát Web nội bộ (`http://uom-mam.local`) để xem ảnh hạt nảy mầm trực tiếp trên điện thoại, xem thông số, bật đèn Flash soi hạt và điều khiển từ xa. |
| **Màn hình LCD 1602 + I2C** | `A4 (SDA) / A5 (SCL)` | Hiển thị tại chỗ nhiệt độ, độ ẩm, nồng độ PPM, giai đoạn (`G1/G2`), chế độ (`A/M`) và trạng thái bơm/sưởi/quạt/đèn. |
| **Nút nhấn G1/G2** | `D8` | Bấm tay trực tiếp tại trạm để chuyển đổi nhanh giữa chế độ ủ hạt (`G1`) và nuôi cây con (`G2`). |

### B. Nhóm cảm biến

| Module | Chân Uno | Công dụng dễ hiểu |
| --- | :---: | --- |
| **Cảm biến DHT22** | `D2` | Đo nhiệt độ & độ ẩm không khí trong buồng ươm, làm dữ liệu để điều khiển tấm sưởi, quạt hút và cửa mái. |
| **Module cảm biến TDS analog** | `A0` | Thả đầu dò vào bình chứa để đo nồng độ dinh dưỡng (**ppm**), giúp bạn biết nước đang loãng hay đậm. *(Bản Bầu Đất thay bằng cảm biến độ ẩm đất điện dung.)* |

### C. Nhóm cơ cấu chấp hành

| Module | Chân Uno | Công dụng dễ hiểu |
| --- | :---: | --- |
| **Module Relay 4 kênh 5V (kích LOW)** | `D4–D7` | "Công tắc điện tử" giúp tín hiệu yếu `5V` từ Arduino đóng/cắt an toàn 4 thiết bị tải `12V`. |
| **Bơm chìm mini 12V + ống Ebb & Flow** | `D4` *(Relay 1)* | Bơm nước từ bình chứa vào đáy khay ươm theo lịch hẹn giờ, cho giá thể hút no ẩm từ dưới lên rồi rút nước về bình (không làm trôi hạt hay tắc béc). |
| **Tấm sưởi đáy** | `D5` *(Relay 2)* | Làm ấm giá thể từ dưới lên ở giai đoạn ủ hạt (`G1`) để kích thích hạt nứt mầm nhanh và đều. |
| **Quạt hút mini 12V** | `D6` *(Relay 3)* | Hút khí nóng và hơi ẩm tù đọng ra ngoài buồng ươm, giúp cây thoáng khí và giảm nguy cơ nấm mốc. |
| **Đèn LED quang hợp** | `D7` *(Relay 4)* | Bổ sung ánh sáng chuẩn ở giai đoạn cây con (`G2`), giúp cây quang hợp đều và không bị vống thân. |
| **Động cơ Servo SG90/MG90S** | `D9` | Tự động đẩy mở cửa mái nhà kính góc `70°` khi nóng/ẩm cao và đóng lại (`0°`) khi cần giữ ẩm. |

### D. Nhóm nguồn & linh kiện bảo vệ

| Linh kiện | Công dụng dễ hiểu |
| --- | --- |
| **Adapter 12V (3A / 5A)** | Nguồn điện tổng cung cấp cho cả 4 tải 12V (bơm, sưởi, quạt, LED) và mạch hạ áp. |
| **Mạch hạ áp LM2596** | Hạ từ `12V` xuống đúng **`5.0V`** ổn định để nuôi Arduino Uno, ESP32-CAM, Relay và Servo. |
| **Cầu chia áp `1kΩ / 2kΩ`** | Giảm tín hiệu `5V` từ chân `D11` Uno xuống `3.33V` an toàn trước khi đưa vào chân `U0R` của ESP32-CAM. |
| **Diode `1N4007`** | Gắn song song ngược cực với bơm và quạt 12V để dập xung điện ngược khi ngắt, tránh làm treo Arduino. |
| **Tụ lọc `470–1000µF`** | Đặt sát chân `5V` của ESP32-CAM và Servo để chống sụt áp gây tự khởi động lại (reset). |

---

## 5. Quy trình vận hành 1 lứa ươm (4 bước ngắn gọn)

1. **Chuẩn bị giá thể & nước:** Dùng mút xốp (`pH = 7`, dùng ngay) hoặc ngâm Rockwool trong nước `pH 5.5–6.0`, gieo `1–2 hạt/lỗ` (có thể rắc lớp mỏng đá Vermiculite). Đổ nước sạch vào bình chứa bên phải.
2. **Chạy G1 (Ngày 1–4):** Cấp điện, đặt trạm ở **`G1` + `AUTO`**. Quan sát hạt qua màn hình LCD hoặc điện thoại tại `http://uom-mam.local`.
3. **Chuyển G2 (Ngày 5–21):** Khi hạt vừa nhú mầm xanh, bấm nút chuyển sang **`G2`** (tắt sưởi, bật đèn `14h/10h`) và thay/pha nước bình chứa thành dung dịch dinh dưỡng loãng **`200–400 ppm`** (`pH 5.5–6.5`).
4. **Chuyển lên thùng trồng:** Khi cây có **2–3 cặp lá thật** và rễ trắng đâm xuyên đáy giá thể, chuyển rọ cây sang **thùng Thủy canh DWC 20–30L** (xem [docs/06-roadmap-stage2-hydroponics.md](docs/06-roadmap-stage2-hydroponics.md)).

---

## Liên kết nhanh trong dự án

- **Danh sách linh kiện & giá tiền:** [BOM_Linh_Kien_Va_Gia_Tien.xlsx](BOM_Linh_Kien_Va_Gia_Tien.xlsx)
- **Sơ đồ đấu nối trực quan (in A4):** [So_Do_Ket_Noi.html](So_Do_Ket_Noi.html)
- **Mô hình 3D tương tác (không dây, kéo & phân tách 26 cụm):** [cad/interactive_3d_viewer.html](cad/interactive_3d_viewer.html)
- **Hướng dẫn nạp code & hiệu chuẩn TDS:** [docs/03-firmware-and-calibration.md](docs/03-firmware-and-calibration.md)
